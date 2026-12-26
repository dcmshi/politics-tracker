"""Federal money flows: contracts, grants, annual and monthly spending, projects.

Sources are the Open Government portal folders under data/raw/canada_open_data/
and StatCan table 10-10-0133.
"""

import tempfile
import zipfile
from pathlib import Path

from ingest.common import raw_files, replace_source, sql_path
from ingest.names import MANY, name_key, name_kind, short_name, stated_name

PORTAL = "canada_open_data"

# Every column is read as text and converted explicitly, so one malformed cell
# becomes NULL instead of failing a 2.5 GB file.
CSV_OPTIONS = "all_varchar = true, header = true, quote = '\"', escape = '\"', max_line_size = 20000000"


def _first_file(folder, pattern, spider=PORTAL):
    """The file a loader needs, or None (with a note) when it is not downloaded."""
    files = raw_files(spider, folder, pattern)
    if not files:
        print(f"note    federal: no {pattern} in data/raw/{spider}/{folder}, skipped")
        return None
    return files[0]


def _english(column):
    """English half of a bilingual 'English | Français' cell (two bar characters occur)."""
    return f"nullif(trim(split_part(replace({column}, '│', '|'), '|', 1)), '')"


def _date(column):
    """A date, or NULL when unreadable or a placeholder such as 1899-12-30 or 9999-12-31."""
    return (
        f"CASE WHEN TRY_CAST({column} AS DATE) BETWEEN DATE '1980-01-01' AND DATE '2100-12-31' "
        f"THEN TRY_CAST({column} AS DATE) END"
    )


def _fiscal_year(date):
    """'2024-25' style label for the April-March year containing a date."""
    start = f"year({date} - INTERVAL 3 MONTH)"
    return f"({start} || '-' || lpad((({start} + 1) % 100)::VARCHAR, 2, '0'))"


# --- Contracts ------------------------------------------------------------------

# The first word is often "The"/"Les"; five letters after it are enough to match
# "Lockheed Martin Canada Inc." with "Lockheed Martin Corporation".
VENDOR_KEY = r"""left(regexp_replace(regexp_replace(lower(vendor_name),
    '^(the|les|le|la|groupe) ', ''), '[^a-z0-9]', '', 'g'), 5)"""

# Before these reports had a solicitation code, the method was a sentence in the
# comments ("This contract was sole sourced."). Checked in this order because
# "non-competitive" also contains "competitive".
COMMENT_METHOD = r"""CASE
    WHEN regexp_matches(comments_en, '(non|not)[ -]?compet|sole[ -]?sourc', 'i') THEN 'non_competitive'
    WHEN regexp_matches(comments_en, 'compet', 'i') THEN 'competitive'
END"""


def _stage_contracts(con, path):
    """Published rows with typed amounts and a sortable reporting quarter."""
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE contract_rows AS
        SELECT
            row_number() OVER () AS row_id,
            reference_number, owner_org, {_english("owner_org_title")} AS organization,
            -- Ids without any digit ("NULL", "N/A", "Acquisition Card") are not ids.
            CASE WHEN regexp_matches(procurement_id, '[0-9]') THEN trim(procurement_id) END AS procurement_id,
            -- One id is typed in several ways: "W8485-04-QH10" and "W8485-04QH10", "F7048" and "f7048".
            regexp_replace(replace(lower(procurement_id), '_x000d_', ''), '[^a-z0-9]', '', 'g') AS procurement_key,
            trim(vendor_name) AS vendor_name, vendor_postal_code, buyer_name,
            {_date("contract_date")} AS contract_date,
            {_date("contract_period_start")} AS contract_period_start,
            {_date("delivery_date")} AS delivery_date,
            TRY_CAST(contract_value AS DOUBLE) AS contract_value,
            TRY_CAST(original_value AS DOUBLE) AS original_value,
            TRY_CAST(amendment_value AS DOUBLE) AS amendment_value,
            instrument_type, economic_object_code, trim(description_en) AS description_en,
            comments_en, additional_comments_en, agreement_type_code, commodity_type, commodity_code,
            country_of_vendor, solicitation_procedure, limited_tendering_reason,
            trade_agreement_exceptions, indigenous_business, former_public_servant,
            contracting_entity, standing_offer_number, ministers_office,
            TRY_CAST(number_of_bids AS INTEGER) AS number_of_bids,
            award_criteria, reporting_period,
            {VENDOR_KEY} AS vendor_key,
            -- Quarter the row was reported in, as 20193 = 2019-20 Q3. A quarter
            -- of the rows lack reporting_period; the reference number usually
            -- carries it, and the contract date is the last resort.
            coalesce(
                TRY_CAST(regexp_replace(regexp_extract(reporting_period,
                    '^20[0-9]{{2}}-(20)?[0-9]{{2}}-Q[1-4]$'), '-.*Q', '') AS INTEGER),
                TRY_CAST(regexp_replace(regexp_extract(reference_number,
                    '20[0-9]{{2}}-(20[0-9]{{2}}-)?Q[1-4]'), '-.*Q|-Q', '') AS INTEGER),
                year(TRY_CAST(contract_date AS DATE) - INTERVAL 3 MONTH) * 10
                    + quarter(TRY_CAST(contract_date AS DATE) - INTERVAL 3 MONTH)
            ) AS quarter_key,
            -- National Defence rows without an original value (nearly all before
            -- 2017) report each amendment's own amount, not the new total.
            owner_org = 'dnd-mdn' AND TRY_CAST(original_value AS DOUBLE) IS NULL AS is_increment
        FROM read_csv({sql_path(path)}, {CSV_OPTIONS})
    """)


def _link_contract_rows(con):
    """Give rows of the same contract the same group id (table contract_groups).

    A department's procurement_id mostly identifies a contract, but it is also
    reused for call-ups under one standing offer and for yearly renewals. Within
    one id, rows are the same contract when they share an original value, or
    share the vendor and either the contract date or the start date. Amendment
    rows (and all rows predating instrument_type, whose amendments are not
    marked) join any row of the same vendor. Vendor spelling varies, hence the key.
    """
    con.execute("""
        CREATE OR REPLACE TEMP TABLE contract_groups AS
        SELECT row_id, row_id AS group_id, owner_org || ':' || procurement_key AS id_key,
            -- NULL link values must not match each other, so they become unique.
            coalesce(CASE WHEN NOT is_increment AND original_value > 0
                THEN original_value::VARCHAR END, 'row' || row_id) AS by_original,
            coalesce(CASE WHEN NOT is_increment
                THEN vendor_key || contract_date END, 'row' || row_id) AS by_date,
            coalesce(CASE WHEN NOT is_increment
                THEN vendor_key || contract_period_start END, 'row' || row_id) AS by_start,
            CASE WHEN owner_org = 'dnd-mdn' AND length(procurement_id) >= 8
                    AND bool_or(is_total_amendment) OVER (PARTITION BY owner_org, procurement_key)
                -- A later running total already includes Defence's earlier
                -- increments, even after the supplier was renamed or replaced.
                THEN 'all'
                WHEN bool_or(is_total_amendment)
                    OVER (PARTITION BY owner_org, procurement_key, vendor_key)
                THEN coalesce(vendor_key, 'row' || row_id)
                -- Otherwise Defence increments only merge when repeated exactly.
                WHEN is_increment THEN concat_ws('|', vendor_key, contract_date, contract_value)
                ELSE 'row' || row_id END AS by_vendor
        FROM (SELECT *, NOT is_increment AND coalesce(instrument_type, 'A') = 'A' AS is_total_amendment
              FROM contract_rows)
        WHERE procurement_id IS NOT NULL
        QUALIFY count(*) OVER (PARTITION BY owner_org, procurement_key) > 1
    """)
    # Spread the smallest row id along the links until nothing changes.
    while True:
        con.execute("""
            CREATE OR REPLACE TEMP TABLE linked AS
            SELECT * REPLACE (least(
                min(group_id) OVER (PARTITION BY id_key, by_original),
                min(group_id) OVER (PARTITION BY id_key, by_date),
                min(group_id) OVER (PARTITION BY id_key, by_start),
                min(group_id) OVER (PARTITION BY id_key, by_vendor)) AS group_id)
            FROM contract_groups
        """)
        changed = con.execute("""
            SELECT count(*) FROM linked JOIN contract_groups USING (row_id)
            WHERE linked.group_id <> contract_groups.group_id
        """).fetchone()[0]
        con.execute("CREATE OR REPLACE TEMP TABLE contract_groups AS FROM linked")
        if not changed:
            break


def load_contracts(con):
    """Proactive Publication of Contracts over $10,000.

    Each published row is a contract, standing offer or amendment as reported in
    one quarter; ``contract_value`` is the running total after that report.
    core.contracts gets one row per contract:

    - value: contract_value of the last report (last quarter, amendments after
      awards, then highest reference number);
    - original_value: first positive original_value reported, else NULL;
    - amendment_value: value - original_value, i.e. the net change since award.
      The published amendment_value is not summed because departments disagree on
      whether it is per amendment or cumulative.

    National Defence's rows from before about 2017 are the exception: amendments
    there carry only their own amount, so each stays a separate entry and totals
    still add up.

    raw.federal_contracts keeps every published row, with contract_id and
    is_latest, for flag queries on columns core.contracts does not have.

    The dataset's "legacy data" file (load-contracts-2020-10-01.csv, 2,470 rows
    dated 2008 to 2020) is left out: 1,844 of its rows match a contract here by
    number, or by two of supplier, date and value. The other 626 are worth
    $41 million, and nothing shows whether they were withdrawn or renumbered.
    """
    path = _first_file("contracts", "contracts.csv")
    if path is None:
        return
    _stage_contracts(con, path)
    _link_contract_rows(con)
    con.execute("""
        CREATE OR REPLACE TABLE raw.federal_contracts AS
        SELECT r.* EXCLUDE (row_id, vendor_key, procurement_key, is_increment),
            -- Reference numbers are unique within a department.
            r.owner_org || ':' || first_value(r.reference_number) OVER (
                PARTITION BY coalesce(g.group_id, r.row_id) ORDER BY r.row_id) AS contract_id,
            row_number() OVER (
                PARTITION BY coalesce(g.group_id, r.row_id)
                ORDER BY r.quarter_key DESC, (r.instrument_type = 'A') DESC NULLS LAST,
                    r.reference_number DESC) = 1 AS is_latest
        FROM contract_rows r LEFT JOIN contract_groups g USING (row_id)
    """)
    con.execute("DROP TABLE contract_rows; DROP TABLE contract_groups; DROP TABLE linked")

    # AC (advance contract award notice) names an intended supplier whom others may
    # challenge. The publisher's schema lists it apart from both its competitive and its
    # non-competitive codes, so it is a method of its own here. The code stays in method_detail.
    replace_source(
        con,
        "core.contracts",
        "federal.contracts",
        f"""
        WITH reports AS (  -- oldest first; the award before amendments reported in the same quarter
            SELECT *, (quarter_key, coalesce(instrument_type, '') = 'A', reference_number) AS age
            FROM raw.federal_contracts
        ), award AS (  -- facts fixed at award, taken from the earliest report that has them
            SELECT contract_id,
                min(contract_date) AS contract_date,
                min(contract_period_start) AS start_date,
                arg_min(original_value, age) FILTER (original_value > 0) AS original_value,
                arg_min(solicitation_procedure, age) AS procedure_code,
                arg_min(limited_tendering_reason, age) AS limited_reason,
                arg_min({COMMENT_METHOD}, age) AS comment_method,
                arg_min(number_of_bids, age) AS number_of_bids,
                arg_min(commodity_type, age) AS commodity_type
            FROM reports GROUP BY contract_id
        )
        SELECT 'federal' AS level, contract_id, r.organization, {stated_name("r.vendor_name")} AS vendor,
            {name_kind("r.vendor_name")} AS vendor_name_kind,
            r.description_en AS description, a.contract_date, a.start_date,
            r.delivery_date AS end_date, r.contract_value AS value, a.original_value,
            r.contract_value - a.original_value AS amendment_value,
            CASE WHEN a.procedure_code IN ('TC', 'OB', 'ST') THEN 'competitive'
                 WHEN a.procedure_code = 'AC' THEN 'advance_notice'
                 WHEN a.procedure_code = 'TN' THEN 'non_competitive'
                 ELSE coalesce(a.comment_method, 'unknown') END AS procurement_method,
            CASE WHEN a.procedure_code IS NOT NULL
                    THEN a.procedure_code || coalesce('; limited tendering reason ' || nullif(a.limited_reason, '00'), '')
                 WHEN a.comment_method IS NOT NULL THEN 'from comments' END AS method_detail,
            a.number_of_bids,
            CASE a.commodity_type WHEN 'G' THEN 'goods' WHEN 'S' THEN 'services'
                WHEN 'C' THEN 'construction' END AS commodity_type,
            '{path.name}' AS source_file
        FROM raw.federal_contracts r JOIN award a USING (contract_id)
        WHERE r.is_latest
    """,
    )


def load_small_contracts(con):
    """Contracts of $10,000 and under: yearly count and value per department.

    raw only, because the publisher names no suppliers. One row per department,
    calendar year and type: goods, services, construction, and purchases on
    acquisition cards, which have no amendments. One department's file has the
    year 0; its year is NULL here.
    """
    path = _first_file("contracts", "contractsa.csv")
    if path is None:
        return
    # The published names vary: contract_goods_number_of, contracts_goods_original_value.
    kinds = {
        kind: (
            f"contract_{kind}_number_of",
            f"contracts_{kind}_original_value",
            f"contracts_{kind}_amendment_value",
        )
        for kind in ("goods", "service", "construction")
    }
    kinds["acquisition_card"] = (
        "acquisition_card_transactions_number_of",
        "acquisition_card_transactions_total_value",
        "NULL",
    )
    selects = " UNION ALL ".join(
        f"""SELECT nullif(CAST(year AS INTEGER), 0) AS year, owner_org,
                {_english("owner_org_title")} AS organization, '{kind}' AS kind,
                CAST({count} AS INTEGER) AS number,
                CAST({value} AS DECIMAL(18, 2)) AS original_value,
                CAST({amendment} AS DECIMAL(18, 2)) AS amendment_value, '{path.name}' AS source_file
            FROM published"""
        for kind, (count, value, amendment) in kinds.items()
    )
    con.execute(f"""
        CREATE OR REPLACE TABLE raw.federal_small_contracts AS
        WITH published AS (FROM read_csv({sql_path(path)}, {CSV_OPTIONS}))
        {selects} ORDER BY ALL
    """)


# --- Grants and contributions ----------------------------------------------------


# Words written in place of an agreement number: "N/A", "None\tNone", "Batch", "-", "0".
NO_AGREEMENT_NUMBER = (
    "regexp_full_match(lower(agreement_number), '(n/?a|none|aucun|nil|batch|withheld|0|[^a-z0-9])+')"
)


# One number is typed in several ways: "000015688" and "15688", "AMP-PAM - 1074" and "AMP-PAM-1074".
AGREEMENT_KEY = "ltrim(trim(regexp_replace(lower(agreement_number), '[^a-z0-9]+', '-', 'g'), '-'), '0')"
# Research councils and Canadian Heritage, which reuse or split agreement numbers across awards.
NUMBERS_REUSED = "('nserc-crsng', 'sshrc-crsh', 'cihr-irsc', 'pch')"


def _join_grant_reports(con):
    """Give reports of one agreement one grant_id where its number or its recipient was reworded.

    A department gives an agreement one ref_number and numbers the amendments under it, so rows
    with the same ref_number are one agreement ("Ryerson University" became "Toronto Metropolitan
    University"). A few departments used one again for something else, so the rows must also share
    the recipient, the agreement number, or the start date together with the value or a part of
    the number. Five references hold another agreement's amendment under the same number: a number
    shared by names without a word in common counts only if the start date, value or program is
    also the same. The councils reuse references freely, even for one person's next award, so
    theirs are left as they are. Works on the temp table grant_reports.
    """
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE grant_links AS
        WITH reports AS (
            SELECT DISTINCT owner_org, ref_number, grant_id, agreement_key, agreement_number,
                agreement_start_date, agreement_value, prog_name_en,
                list_filter(regexp_split_to_array(strip_accents(lower(recipient_legal_name)), '[^a-z0-9]+'),
                    lambda word: length(word) >= 4) AS words,
                -- Longer than recipient_key: many names begin with "Canadian" or "University".
                left(regexp_replace(strip_accents(lower(recipient_legal_name)), '[^a-z0-9]', '', 'g'), 12) AS recipient,
                nullif(regexp_extract(agreement_number, '[0-9]{{4,}}'), '') AS number_part
            FROM grant_reports WHERE NOT reports_additions AND owner_org NOT IN {NUMBERS_REUSED}
            WINDOW same_reference AS (PARTITION BY owner_org, ref_number)
            QUALIFY min(grant_id) OVER same_reference <> max(grant_id) OVER same_reference
        )
        SELECT DISTINCT a.grant_id, b.grant_id AS other_id
        FROM reports a JOIN reports b USING (owner_org, ref_number)
        WHERE a.grant_id <> b.grant_id AND (
            a.recipient = b.recipient
            OR (a.agreement_key = b.agreement_key AND (
                list_has_any(a.words, b.words) OR a.agreement_start_date = b.agreement_start_date
                OR a.agreement_value = b.agreement_value OR a.prog_name_en = b.prog_name_en))
            OR (a.agreement_start_date = b.agreement_start_date AND (
                a.agreement_value = b.agreement_value OR a.agreement_number IS NULL OR b.agreement_number IS NULL
                OR contains(a.agreement_number, b.number_part) OR contains(b.agreement_number, a.number_part))))
    """)
    con.execute(
        "CREATE OR REPLACE TEMP TABLE grant_groups AS SELECT DISTINCT grant_id, grant_id AS group_id FROM grant_links"
    )
    # Spread the first id in the alphabet along the links until nothing changes.
    while True:
        con.execute("""
            CREATE OR REPLACE TEMP TABLE joined_groups AS
            SELECT g.grant_id, least(g.group_id, min(o.group_id)) AS group_id
            FROM grant_groups g JOIN grant_links l USING (grant_id) JOIN grant_groups o ON o.grant_id = l.other_id
            GROUP BY g.grant_id, g.group_id
        """)
        changed = con.execute("""
            SELECT count(*) FROM joined_groups j JOIN grant_groups g USING (grant_id)
            WHERE j.group_id <> g.group_id
        """).fetchone()[0]
        con.execute("CREATE OR REPLACE TEMP TABLE grant_groups AS FROM joined_groups")
        if not changed:
            break
    con.execute("""
        UPDATE grant_reports SET grant_id = g.group_id FROM grant_groups g
        WHERE grant_reports.grant_id = g.grant_id AND g.group_id <> g.grant_id
    """)
    con.execute("DROP TABLE grant_links; DROP TABLE grant_groups; DROP TABLE joined_groups")


def _read_programs(con):
    """Read the program from the description of the grants whose program field is blank.

    Departments leave the field empty and still name the program: "Exchanges Canada" as the description,
    "Contributions under Pacific Integrated Commercial Fisheries Initiative (PICFI)", or a benefit of Veterans
    Affairs as the description of a batch report. A text counts as the name of a program only if

    - it is, whole, a name that the same department writes in its program field elsewhere. Case, accents,
      punctuation, an abbreviation at the end and opening words such as "Contributions under the" do not
      matter. The program then gets the department's most used spelling;
    - or the entry is a batch report, which adds up what one program paid to many, and the text is short
      enough to be a name.

    The description is tried before the title. Anything else says what a project is about, so the program
    stays unknown: a program that a description only mentions may be a partner's or another one. Works on
    the temp table grant_reports; program_from is "description" where the name came from here.
    """
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE program_names AS
        SELECT owner_org, {name_key("program")} AS key, mode(program ORDER BY program) AS name
        FROM grant_reports WHERE program IS NOT NULL GROUP BY ALL HAVING key IS NOT NULL
    """)
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE programs_read AS
        WITH unnamed AS (
            SELECT DISTINCT owner_org, description_en, agreement_title_en,
                coalesce({name_kind("recipient_legal_name")} = '{MANY}', false) AS is_batch
            FROM grant_reports WHERE program IS NULL
        ), texts AS (
            SELECT *, unnest([description_en, agreement_title_en]) AS text, unnest([1, 2]) AS place FROM unnamed
        ), found AS (
            SELECT t.*, coalesce(whole.name, rest.name) AS known,
                CASE WHEN is_batch THEN {short_name("text")} END AS batch
            FROM texts t
            LEFT JOIN program_names whole ON whole.owner_org = t.owner_org AND whole.key = {name_key("text")}
            LEFT JOIN program_names rest ON rest.owner_org = t.owner_org AND rest.key = {name_key("text", opening=True)}
        )
        SELECT owner_org, description_en, agreement_title_en, is_batch,
            coalesce(arg_min(known, place), arg_min(batch, place)) AS name
        FROM found GROUP BY ALL HAVING name IS NOT NULL
    """)
    con.execute(f"""
        UPDATE grant_reports SET program = p.name, program_from = 'description' FROM programs_read p
        WHERE grant_reports.program IS NULL AND grant_reports.owner_org = p.owner_org
            AND grant_reports.description_en IS NOT DISTINCT FROM p.description_en
            AND grant_reports.agreement_title_en IS NOT DISTINCT FROM p.agreement_title_en
            AND coalesce({name_kind("recipient_legal_name")} = '{MANY}', false) = p.is_batch
    """)
    con.execute("DROP TABLE program_names; DROP TABLE programs_read")


def load_grants(con):
    """Proactive Disclosure of Grants and Contributions.

    Each published row is an agreement (amendment_number 0) or an amendment to
    it. agreement_value is the new total after the amendment, so an agreement
    counts once, at its last amendment. Two things complicate that:

    - Some departments give every amendment a new ref_number; those rows are tied
      together by agreement_number and recipient. The research councils and
      Canadian Heritage reuse or split agreement numbers across separate awards,
      so for them (and for placeholders such as "N/A" and numbers shared by many
      recipients) the ref_number identifies the award.
    - The number or the recipient's name is often reworded in an amendment. Rows with
      the same ref_number are joined again (see _join_grant_reports).
    - A few agreements are renewed under the same number (TRIUMF's five-year
      contribution). An original (amendment 0) that starts once everything
      before it has ended is a new agreement, with ":2", ":3"... in its id.
    - Indigenous Services and Crown-Indigenous Relations report the amount *added*
      by each amendment, up to 2025-26. Their rows from 2026-27 (six-digit
      suffix) carry the running total. Value is that total when there is one,
      otherwise the sum of the additions.
    - The program is left blank on many. Its French field, which some departments fill in instead, is
      read next, then the description (see _read_programs).

    raw.federal_grants keeps every published row with grant_id, is_latest, program and program_from.
    """
    path = _first_file("grants", "grants.csv")
    if path is None:
        return
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE grant_rows AS
        SELECT ref_number, TRY_CAST(amendment_number AS INTEGER) AS amendment_number,
            {_date("amendment_date")} AS amendment_date,
            -- Published as codes or words: "G", "Grant", "GRANT".
            upper(left(trim(agreement_type), 1)) AS agreement_type,
            recipient_type, recipient_business_number,
            {_english("recipient_legal_name")} AS recipient_legal_name,
            trim(recipient_operating_name) AS recipient_operating_name,
            recipient_country, recipient_province, {_english("recipient_city")} AS recipient_city,
            recipient_postal_code, {_english("federal_riding_name_en")} AS federal_riding_name_en,
            federal_riding_number, {_english("prog_name_en")} AS prog_name_en,
            coalesce({stated_name(_english("prog_name_en"))}, {short_name(_english("prog_name_fr"))}) AS program,
            NULL::VARCHAR AS program_from,
            trim(agreement_title_en) AS agreement_title_en,
            CASE WHEN NOT {NO_AGREEMENT_NUMBER} THEN trim(agreement_number) END AS agreement_number,
            CASE WHEN NOT {NO_AGREEMENT_NUMBER} THEN {AGREEMENT_KEY} END AS agreement_key,
            TRY_CAST(agreement_value AS DOUBLE) AS agreement_value,
            {_date("agreement_start_date")} AS agreement_start_date,
            {_date("agreement_end_date")} AS agreement_end_date,
            trim(description_en) AS description_en, owner_org,
            {_english("owner_org_title")} AS organization,
            left(regexp_replace(lower(recipient_legal_name), '[^a-z0-9]', '', 'g'), 6) AS recipient_key,
            owner_org IN ('isc-sac', 'aandc-aadnc') AS reports_additions,
            regexp_matches(ref_number, 'Qrt[1-4]-[0-9]{{6}}$') AS has_total
        FROM read_csv({sql_path(path)}, {CSV_OPTIONS})
    """)
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE grant_reports AS
        WITH shared AS (
            SELECT owner_org, agreement_key FROM grant_rows
            WHERE NOT reports_additions AND agreement_key IS NOT NULL
            GROUP BY ALL HAVING count(DISTINCT recipient_key) > 5
        ), named AS (
            SELECT g.*, CASE
                WHEN g.agreement_key IS NULL OR s.agreement_key IS NOT NULL
                    OR g.owner_org IN {NUMBERS_REUSED}
                    THEN g.owner_org || ':' || g.ref_number
                WHEN g.reports_additions THEN g.owner_org || ':' || g.agreement_number
                ELSE concat_ws(':', g.owner_org, g.agreement_number, g.recipient_key) END AS own_id,
                own_id = concat_ws(':', g.owner_org, g.agreement_number, g.recipient_key) AS has_number
            FROM grant_rows g LEFT JOIN shared s USING (owner_org, agreement_key)
        ), keyed AS (
            SELECT * EXCLUDE (own_id, has_number), CASE WHEN has_number
                THEN min(own_id) OVER (PARTITION BY has_number, owner_org, agreement_key, recipient_key)
                ELSE own_id END AS base_id
            FROM named
        ), renewals AS (
            SELECT *, NOT reports_additions AND amendment_number = 0
                AND agreement_start_date > max(agreement_start_date) OVER earlier
                AND agreement_start_date >= max(agreement_end_date) OVER earlier AS is_renewal
            FROM keyed
            WINDOW earlier AS (PARTITION BY base_id
                ORDER BY agreement_start_date, agreement_end_date, ref_number, amendment_number
                ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING)
        ), terms AS (
            SELECT *, 1 + count(*) FILTER (is_renewal) OVER (PARTITION BY base_id
                ORDER BY agreement_start_date, agreement_end_date, ref_number, amendment_number
                ROWS UNBOUNDED PRECEDING) AS term
            FROM renewals
        )
        SELECT * EXCLUDE (base_id, is_renewal, term),
            base_id || CASE WHEN term > 1 THEN ':' || term ELSE '' END AS grant_id
        FROM terms
    """)
    _join_grant_reports(con)
    _read_programs(con)
    con.execute("""
        CREATE OR REPLACE TABLE raw.federal_grants AS
        SELECT * EXCLUDE (recipient_key, agreement_key),
            row_number() OVER (PARTITION BY grant_id
                ORDER BY has_total DESC, amendment_number DESC,
                    coalesce(amendment_date, agreement_start_date) DESC NULLS LAST,
                    ref_number DESC, agreement_value DESC, recipient_legal_name, prog_name_en) = 1 AS is_latest
        FROM grant_reports
    """)
    con.execute("DROP TABLE grant_rows; DROP TABLE grant_reports")
    replace_source(
        con,
        "core.grants",
        "federal.grants",
        f"""
        WITH numbered AS (
            SELECT *, split_part(ref_number, '-', 1) AS office, coalesce(agreement_number, grant_id) AS claim,
                regexp_extract(ref_number, '20[0-9]{{2}}-20[0-9]{{2}}-Qrt[1-4]') AS quarter,
                row_number() OVER (PARTITION BY claim, office, quarter, amendment_number, amendment_date,
                    agreement_start_date, agreement_value ORDER BY ref_number) AS copy
            FROM raw.federal_grants WHERE reports_additions
        ), reported AS (
            -- When the department split in 2019, both halves reported some of the same
            -- amounts (references 910A-... and 1910-..., or 0420-...). Those count once.
            SELECT * FROM numbered
            QUALIFY row_number() OVER (PARTITION BY claim, quarter, amendment_number, amendment_date,
                agreement_start_date, agreement_value, copy ORDER BY office) = 1
        ), additions AS (
            SELECT grant_id,
                -- One amendment can be split over several rows, so all rows of
                -- the last amendment that carries a total are added together.
                coalesce(
                    sum(agreement_value) FILTER (has_total AND amendment_number = last_total),
                    sum(agreement_value)) AS value,
                arg_max({{'name': program, 'read_from': program_from}}, (agreement_value, program))
                    FILTER (program IS NOT NULL) AS main_program
            FROM (SELECT *, max(amendment_number) FILTER (has_total)
                      OVER (PARTITION BY grant_id) AS last_total
                  FROM reported)
            GROUP BY grant_id
        )
        SELECT 'federal' AS level, g.grant_id, g.organization,
            -- An Indigenous Services agreement covers many programs; the one with
            -- the largest single amount stands for it.
            coalesce(a.main_program.name, g.program) AS program,
            CASE WHEN a.main_program IS NULL THEN g.program_from ELSE a.main_program.read_from END AS program_from,
            {stated_name("g.recipient_legal_name")} AS recipient,
            {name_kind("g.recipient_legal_name")} AS recipient_name_kind,
            CASE g.recipient_type
                WHEN 'A' THEN 'Indigenous recipients'
                WHEN 'F' THEN 'For-profit organizations'
                WHEN 'G' THEN 'Government'
                WHEN 'I' THEN 'International (non-government)'
                WHEN 'N' THEN 'Not-for-profit organizations and charities'
                WHEN 'O' THEN 'Other'
                WHEN 'P' THEN 'Individual or sole proprietorships'
                WHEN 'S' THEN 'Academia' END AS recipient_type,
            g.recipient_city, g.recipient_province, g.federal_riding_name_en AS district,
            coalesce(g.agreement_title_en, g.description_en) AS description,
            -- Veterans Affairs reports each program's yearly payments as one "batch
            -- report" row dated at the program's launch; use the reported year.
            CASE WHEN g.recipient_legal_name = 'batch report'
                THEN make_date(regexp_extract(g.ref_number, '(20[0-9]{{2}})-20', 1)::INTEGER, 4, 1)
                ELSE g.agreement_start_date END AS agreement_date, g.agreement_end_date AS end_date,
            coalesce(a.value, g.agreement_value) AS value, '{path.name}' AS source_file
        FROM raw.federal_grants g LEFT JOIN additions a USING (grant_id)
        WHERE g.is_latest AND (a.grant_id IS NOT NULL OR NOT g.reports_additions)
    """,
    )


# --- Fiscal Monitor (StatCan 10-10-0133) -------------------------------------------


def load_fiscal_monitor(con):
    """StatCan 10-10-0133: monthly federal revenues and expenses, in millions.

    Expenses are published as "Program expenses" and "Public debt charges" under
    a "C. Expenses" total; only those two and "B. Revenues" (which has no parts)
    are loaded. The balance, and the borrowing lines that finance it, stay in
    raw.federal_monthly_operations.
    """
    path = _first_file("federal_monthly_operations", "*.zip", spider="statcan")
    if path is None:
        return
    with tempfile.TemporaryDirectory() as folder, zipfile.ZipFile(path) as archive:
        name = next(n for n in archive.namelist() if n.endswith(".csv") and "MetaData" not in n)
        csv = Path(archive.extract(name, folder))
        con.execute(f"""
            CREATE OR REPLACE TABLE raw.federal_monthly_operations AS
            SELECT CAST(REF_DATE || '-01' AS DATE) AS month,
                "Central government operations" AS line, COORDINATE AS coordinate,
                SCALAR_FACTOR AS scalar_factor,
                TRY_CAST(VALUE AS DOUBLE) * power(10, CAST(SCALAR_ID AS INTEGER)) AS amount,
                STATUS AS status
            FROM read_csv({sql_path(csv)}, all_varchar = true, header = true)
        """)
    replace_source(
        con,
        "core.spending",
        "federal.fiscal_monitor",
        f"""
        SELECT 'federal' AS level, {_fiscal_year("month")} AS fiscal_year,
            month::DATE AS period_start, last_day(month) AS period_end, 'month' AS grain,
            regexp_replace(line, '^[A-Z]\\. ', '') AS category,
            CASE line WHEN 'B. Revenues' THEN 'revenue' ELSE 'actual' END AS measure,
            amount, '{path.name}' AS source_file
        FROM raw.federal_monthly_operations
        WHERE line IN ('B. Revenues', 'Program expenses', 'Public debt charges')
          AND amount IS NOT NULL
    """,
    )


# --- GC InfoBase (annual spending) ---------------------------------------------------

# Files kept as published in raw.infobase_<name>: they back the core rows below or
# hold results, staffing and vote detail that has no core table.
INFOBASE_RAW = {
    "votes": "eav_eac_en.csv",  # authorities and spending by vote / statutory item
    "standard_objects": "eso_eac_en.csv",  # spending by expense category
    "estimates_voted": "abv_apc_en.csv",  # Main and Supplementary Estimates, voted
    "estimates_statutory": "sa_al_en.csv",  # same, statutory forecasts
    "transfer_payments": "tp_pt_en.csv",  # each grant and contribution program
    "programs": "programs.csv",  # program names, one row per program and year
    "programs_spending": "programs_spending.csv",
    "programs_ftes": "programs_ftes.csv",
    "plan_explanations": "rbpo_rppo_en.csv",  # planned vs actual with the reason for the gap
    "results": "pipo_irpo_en.csv",  # indicators with targets and status, 2020-21 on
    "results_2017_18": "a_per_1718_en.csv",
    "results_values": "programs_results.csv",  # these three link by id, 2018-19 on
    "results_indicators": "programs_indicators.csv",
    "results_outcomes": "programs_outcomes.csv",
}


def _year_columns(start_year):
    """level, fiscal_year and period columns for an April-start year."""
    start = f"make_date({start_year}, 4, 1)"
    return (
        f"'federal' AS level, {_fiscal_year(start)} AS fiscal_year, "
        f"{start} AS period_start, make_date({start_year} + 1, 3, 31) AS period_end"
    )


def _annual_columns(start_year):
    """The same for core.spending, which also names the length of the period."""
    return f"'year' AS grain, {_year_columns(start_year)}"


def load_infobase(con):
    """GC InfoBase: federal spending by fiscal year, from Public Accounts and Estimates.

    The folder holds the same dollars cut several ways, so one file is used per
    breakdown and each breakdown is its own source. Never add sources together:

    - federal.infobase_org: per organization. actual and authority from
      eav_eac_en.csv (2011-12 on); budget is the Main Estimates only
      (abv_apc_en.csv voted + sa_al_en.csv statutory, 2013-14 on), because the
      Supplementary Estimates are changes made during the year.
    - federal.infobase_object: the same actual dollars by expense category, from
      eso_eac_en.csv. Revenues that departments earn are negative categories.
    - federal.infobase_program: actual and planned per program, from
      programs_spending.csv. CSIS and CSE publish no programs, so it totals
      slightly less than the other two.
    - federal.infobase_staff, in core.staffing: full-time equivalents per program,
      from programs_ftes.csv.
    """
    present = {f.name: f for f in raw_files(PORTAL, "gc_infobase", "*.csv")}
    missing = sorted(set(INFOBASE_RAW.values()) - set(present))
    if missing:
        print(f"note    federal: gc_infobase skipped, missing {', '.join(missing)}")
        return
    for name, file_name in INFOBASE_RAW.items():
        # "." means no value. French text and methodology essays are left out.
        con.execute(f"""
            CREATE OR REPLACE TABLE raw.infobase_{name} AS
            SELECT COLUMNS(lambda c: NOT ends_with(c, '_fr') AND NOT starts_with(c, 'methodology'))
            FROM read_csv({sql_path(present[file_name])}, header = true, quote = '"', escape = '"',
                nullstr = ['', '.'], sample_size = -1, max_line_size = 20000000)
        """)

    # Labels are "FY 2011-12" or "FY 2011-2012"; both start the year at character 4.
    year = "CAST(substr(fy_ef, 4, 4) AS INTEGER)"
    replace_source(
        con,
        "core.spending",
        "federal.infobase_org",
        f"""
        WITH amounts AS (
            SELECT {year} AS y, org_name AS organization, 'actual' AS measure,
                expenditures AS amount, 'eav_eac_en.csv' AS source_file FROM raw.infobase_votes
            UNION ALL
            SELECT {year}, org_name, 'authority', authorities, 'eav_eac_en.csv' FROM raw.infobase_votes
            UNION ALL
            SELECT {year}, organization, 'budget', authorities, 'abv_apc_en.csv; sa_al_en.csv'
            FROM (SELECT fy_ef, organization, estimates_document, authorities
                  FROM raw.infobase_estimates_voted
                  UNION ALL
                  SELECT fy_ef, organization, estimates_document, authorities
                  FROM raw.infobase_estimates_statutory)
            WHERE estimates_document = 'Main Estimates'
        )
        SELECT {_annual_columns("y")}, trim(organization) AS organization, measure,
            sum(amount) AS amount, source_file
        FROM amounts WHERE amount IS NOT NULL
        GROUP BY y, trim(organization), measure, source_file
    """,
    )
    replace_source(
        con,
        "core.spending",
        "federal.infobase_object",
        f"""
        SELECT {_annual_columns(year)}, trim(org_name) AS organization, sobj_en AS category,
            'actual' AS measure, expenditures AS amount, 'eso_eac_en.csv' AS source_file
        FROM raw.infobase_standard_objects WHERE expenditures IS NOT NULL
    """,
    )
    # Actuals start in 2013-14: earlier years lack about $57B of Finance's
    # transfers and debt charges. Plans start in 2018-19: 2017-18 covers only some
    # departments. Each row's plan 1 is for its own year; plans 2 and 3 are for the
    # next two, used only from the newest edition, for years that have no own row.
    replace_source(
        con,
        "core.spending",
        "federal.infobase_program",
        f"""
        WITH names AS (
            SELECT org_id, max(org_name) AS org_name FROM raw.infobase_votes GROUP BY org_id
        ), latest AS (SELECT max(year) AS y FROM raw.infobase_programs_spending
        ), amounts AS (
            SELECT year, year AS y, organization_id, program_id, program_code, 'actual' AS measure,
                expenditure AS amount FROM raw.infobase_programs_spending WHERE year >= 2013
            UNION ALL
            SELECT year, year, organization_id, program_id, program_code, 'planned',
                expenditure_planned_1 FROM raw.infobase_programs_spending WHERE year >= 2018
            UNION ALL
            SELECT year, year + 1, organization_id, program_id, program_code, 'planned',
                expenditure_planned_2 FROM raw.infobase_programs_spending, latest WHERE year = latest.y
            UNION ALL
            SELECT year, year + 2, organization_id, program_id, program_code, 'planned',
                expenditure_planned_3 FROM raw.infobase_programs_spending, latest WHERE year = latest.y
        )
        SELECT {_annual_columns("a.y")}, trim(n.org_name) AS organization,
            coalesce(trim(p.name_en), a.program_code) AS program, a.measure, a.amount,
            'programs_spending.csv' AS source_file
        FROM amounts a
        LEFT JOIN names n ON n.org_id = a.organization_id
        LEFT JOIN raw.infobase_programs p
            ON p.id = a.program_id AND p.year = a.year AND p.type = 'program'
        WHERE a.amount IS NOT NULL
    """,
    )
    _load_staff(con)


def _load_staff(con):
    """Full-time equivalents per program, from the raw tables load_infobase has just made.

    2010-11 holds four organizations only and is left out. Plans are each year's own; the
    newest year has nothing but a plan until its results are reported.
    """
    replace_source(
        con,
        "core.staffing",
        "federal.infobase_staff",
        f"""
        WITH names AS (
            SELECT org_id, trim(max(org_name)) AS org_name FROM raw.infobase_votes GROUP BY org_id
        ), staff AS (
            UNPIVOT (SELECT year, organization_id, program_id, program_code, fte AS actual, fte_planned_1 AS planned
                     FROM raw.infobase_programs_ftes WHERE year >= 2011)
            ON actual, planned INTO NAME measure VALUE fte
        )
        SELECT {_year_columns("s.year")}, n.org_name AS organization,
            coalesce(trim(p.name_en), s.program_code) AS program, s.measure, s.fte,
            'programs_ftes.csv' AS source_file
        FROM staff s
        JOIN names n ON n.org_id = s.organization_id
        LEFT JOIN raw.infobase_programs p
            ON p.id = s.program_id AND p.year = s.year AND p.type = 'program'
    """,
    )


# --- Infrastructure projects ---------------------------------------------------------


def load_infrastructure_projects(con):
    """Projects funded by Housing, Infrastructure and Communities Canada since 2002.

    The bilingual list is used; the second file in the folder is an older
    extract of it. total_cost is the cost that qualifies for federal money,
    which can be less than the whole project's. A start or end date is the
    actual one, or the forecast while there is none. No status is published, so
    it is read from which actual dates are filled in. No coordinates are
    published. raw.federal_infrastructure_projects keeps both kinds of date.
    """
    path = _first_file("infrastructure_projects", "project-list-liste-de-projets-bil.csv")
    if path is None:
        return
    with tempfile.TemporaryDirectory() as folder:
        # Published in Windows-1252, which DuckDB reads only with an extension.
        csv = Path(folder) / "projects.csv"
        csv.write_text(path.read_text(encoding="cp1252"), encoding="utf-8")
        con.execute(f"""
            CREATE OR REPLACE TABLE raw.federal_infrastructure_projects AS
            SELECT PROJECT_NUMBER AS project_id, trim(PROJECT_TITLE, E' \t') AS title,
                PROGRAM_EN AS program, STANDARD_CATEGORY AS category, LOCATION AS location,
                upper(REGION_CD) AS province, ULTIMATE_RECIPIENT_EN AS recipient,
                {_date("APPROVED_DATE")} AS approved_date, {_date("ANNOUNCEMENT_DATE")} AS announcement_date,
                {_date("CONSTRUCTION_START_DATE")} AS actual_start, {_date("CONSTRUCTION_END_DATE")} AS actual_end,
                {_date("CONST_START_FORECAST_DATE")} AS forecast_start, {_date("CONST_END_FORECAST_DATE")} AS forecast_end,
                TRY_CAST(FEDERAL_CONTRIBUTION AS DECIMAL(18, 2)) AS federal_contribution,
                TRY_CAST(TOTAL_ELIGIBLE_COST AS DECIMAL(18, 2)) AS total_eligible_cost,
                '{path.name}' AS source_file
            FROM read_csv({sql_path(csv)}, {CSV_OPTIONS})
        """)
    replace_source(
        con,
        "core.infrastructure_projects",
        "federal.infrastructure_projects",
        """
        SELECT 'federal' AS level, project_id, title, category, program,
            'Department of Housing, Infrastructure and Communities' AS organization, recipient,
            location AS municipality, province,
            CASE WHEN actual_end IS NOT NULL THEN 'Complete'
                 WHEN actual_start IS NOT NULL THEN 'Under construction'
                 ELSE 'Planning' END AS status,
            coalesce(actual_start, forecast_start) AS start_date,
            coalesce(actual_end, forecast_end) AS end_date,
            total_eligible_cost AS total_cost, federal_contribution AS government_contribution, source_file
        FROM raw.federal_infrastructure_projects
    """,
    )


LOADERS = {
    "contracts": load_contracts,
    "small_contracts": load_small_contracts,
    "grants": load_grants,
    "fiscal_monitor": load_fiscal_monitor,
    "infobase": load_infobase,
    "infrastructure_projects": load_infrastructure_projects,
}
