"""Political contributions: Elections Canada (1993 on), Elections Ontario (2014 on) and Toronto (2018).

A contribution is private money given to a party, riding association, candidate or contestant.
It is not public spending and is never added to any.

These files name private people. Their names stay in schema raw, in the tables made here, and are
not in core.donations, which holds who received the money, how much, when and what kind of donor
gave it. Addresses are not loaded at all. So nothing built on core can show or look up a donor.

The same contribution is reported several times: in a party's quarterly and its annual return, in
a contestant's weekly reports and the final one, as filed and again as reviewed. core.donations
takes each from one return only:
    federal   the year's (or campaign's) full return, as reviewed if Elections Canada has reviewed it,
              else as filed; interim reports only where there is no full return yet
    Ontario   the filed return; what parties and contestants report within days only for a year in
              which none of their kind has filed yet
    Toronto   each candidate's one statement, as the City published it
"""

import io
import zipfile
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from python_calamine import CalamineWorkbook

from ingest import common
from ingest.common import first_match, raw_files, replace_source, shelf, sql_path, table_from_rows, zipped_csv

FEDERAL, ONTARIO = "donations.elections_canada", "donations.elections_ontario"
TORONTO = "donations.toronto"

# The files Elections Canada closed in 2016 are in the Windows encoding; the weekly ones are UTF-8.
CLOSED_FILES = ("candidate_", "party_")

# Published column -> name in raw.federal_contributions. The files differ in which they have.
FEDERAL_COLUMNS = {
    "Political Entity": "recipient_kind",
    "Recipient ID": "recipient_id",
    "Recipient": "recipient",
    "Political Party of Recipient": "party",
    "Political Party": "party",
    "Electoral District": "district",
    "Electoral event": "event",
    "Fiscal/Election date": "period_end",
    "Fiscal date": "period_end",
    "Financial Report": "return_name",
    "Part Number of Return": "return_part",
    "Financial Report part": "return_part_name",
    "Contributor type": "contributor_type",
    "Contributor name": "contributor",
    "Contributor Province": "contributor_province",
    "Contribution Received date": "received_date",
    "Monetary amount": "monetary",
    "Contribution amount": "monetary",
    "Non-Monetary amount": "non_monetary",
    "Contribution given through": "given_through",
    "Leadership contestant": "directed_to",
}
# Never loaded: where a donor lives. The donor's name in parts repeats the whole name.
NOT_LOADED = {
    "Contributor City",
    "Contributor Postal code",
    "Contributor last name",
    "Contributor first name",
    "Contributor middle initial",
    "Recipient last name",
    "Recipient first name",
    "Recipient middle initial",
    "Form ID",
    "Type of organization that contribution was given through",
    "Address of organization that contribution was given through",
}


@contextmanager
def _unzipped(path):
    """The one CSV in a zip file, in UTF-8, beside the database for DuckDB to read."""
    if not path.name.startswith(CLOSED_FILES):
        with zipped_csv(path) as csv:
            yield csv
        return
    with TemporaryDirectory(dir=common.RAW_DIR.parent) as folder, zipfile.ZipFile(path) as archive:
        (member,) = [name for name in archive.namelist() if name.lower().endswith(".csv")]
        target = Path(folder, "contributions.csv")
        with archive.open(member) as source, open(target, "wb") as copy:
            while piece := source.read(16 * 1024 * 1024):
                copy.write(piece.decode("cp1252", "replace").encode())
        yield target


def _csv(path):
    return f"read_csv({sql_path(path)}, header = true, all_varchar = true, quote = '\"', escape = '\"', strict_mode = false)"


def _federal_select(con, csv, file_name):
    """One published file with the columns of raw.federal_contributions."""
    header = [row[0] for row in con.execute(f"DESCRIBE SELECT * FROM {csv}").fetchall()]
    names = {column: FEDERAL_COLUMNS.get(column.strip()) for column in header}
    unknown = {column.strip() for column, name in names.items() if name is None} - NOT_LOADED
    if unknown:
        raise ValueError(f"{file_name} has new columns: {sorted(unknown)}")
    values = []
    for column, name in names.items():
        text = f"nullif(trim(\"{column}\"), '')"
        if name in ("monetary", "non_monetary"):
            values.append(f"CAST({text} AS DECIMAL(18, 2)) AS {name}")
        elif name in ("period_end", "received_date"):
            values.append(f"try_cast({text} AS DATE) AS {name}")
        elif name:
            values.append(f"{text} AS {name}")
    # "Reviewed" is Elections Canada's word for a return it has checked and corrected.
    reviewed = "_audt_" in file_name
    return f"SELECT {', '.join(values)}, {reviewed} AS reviewed, '{file_name}' AS source_file FROM {csv}"


FEDERAL_RECIPIENTS = """CASE
    WHEN recipient_kind ILIKE 'candidate%' THEN 'candidate'
    WHEN recipient_kind ILIKE 'leadership%' THEN 'leadership_contestant'
    WHEN recipient_kind ILIKE 'nomination%' THEN 'nomination_contestant'
    WHEN recipient_kind ILIKE 'registered assoc%' THEN 'riding_association'
    WHEN recipient_kind ILIKE 'registered part%' THEN 'party' END"""

# Some closed files give one type in French.
DONOR_CLASS = """CASE
    WHEN contributor ILIKE 'Contributions of $% or less/%' THEN 'small_total'
    WHEN contributor_type ILIKE 'individual%' THEN 'individual'
    WHEN contributor_type ILIKE '%association%' OR contributor_type ILIKE '%organization%'
        AND contributor_type NOT ILIKE 'business%' OR contributor_type ILIKE 'unincorporated%'
        OR contributor_type ILIKE 'corporations without%' OR contributor_type ILIKE 'registered part%'
        THEN 'other_organization'
    WHEN contributor_type ILIKE 'business%' OR contributor_type ILIKE 'corporation%' THEN 'business'
    WHEN contributor_type ILIKE 'trade%' OR contributor_type ILIKE 'syndicat%' THEN 'union'
    WHEN contributor_type ILIKE 'government%' THEN 'government'
    ELSE 'unknown' END"""


def load_elections_canada(con):
    """Contributions to federal parties, riding associations, candidates and contestants."""
    files = raw_files("page_links", "elections_canada_contributions", "*.zip")
    if not files:
        print("note    donations.elections_canada: no files, skipped")
        return
    con.execute("""
        CREATE OR REPLACE TABLE raw.federal_contributions (
            recipient_kind VARCHAR, recipient_id VARCHAR, recipient VARCHAR, party VARCHAR, district VARCHAR,
            event VARCHAR, period_end DATE, return_name VARCHAR, return_part VARCHAR, return_part_name VARCHAR,
            contributor_type VARCHAR, contributor VARCHAR, contributor_province VARCHAR, received_date DATE,
            monetary DECIMAL(18, 2), non_monetary DECIMAL(18, 2), given_through VARCHAR, directed_to VARCHAR,
            reviewed BOOLEAN, source_file VARCHAR)
    """)
    for path in files:
        with _unzipped(path) as csv:
            select = _federal_select(con, _csv(csv), path.name)
            con.execute(f"INSERT INTO raw.federal_contributions BY NAME {select}")

    # Which return to take for each recipient and period. A party's quarters are matched to its year by
    # name, because each return has a number of its own; weekly reports to the contest by the
    # contestant's number.
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE federal_returns AS
        WITH listed AS (
            SELECT DISTINCT {FEDERAL_RECIPIENTS} AS recipient_type, recipient_kind, recipient_id, recipient,
                period_end, return_name, reviewed, source_file,
                return_name ILIKE '%quarterly%' OR return_name ILIKE '%weekly%' AS interim,
                -- Money received before the 2004 and 2007 rules is on a form of its own, filed with the rest.
                return_name ILIKE 'contributions received prior%' AS earlier_form
            FROM raw.federal_contributions
        ), grouped AS (
            SELECT *, CASE WHEN recipient_type = 'party' THEN recipient || ' ' || year(period_end)
                ELSE recipient_id || ' ' || period_end END AS account
            FROM listed
        )
        SELECT * FROM grouped
        QUALIFY dense_rank() OVER (
            PARTITION BY recipient_type, account, earlier_form
            ORDER BY interim, NOT reviewed) = 1
    """)
    replace_source(
        con,
        "core.donations",
        FEDERAL,
        f"""
        SELECT 'federal' AS level, r.recipient_type, c.recipient, c.party, c.district, c.event,
            year(c.period_end) AS year, c.period_end, {DONOR_CLASS} AS donor_class,
            c.received_date AS donation_date,
            coalesce(c.monetary, 0) + coalesce(c.non_monetary, 0) AS amount,
            CASE WHEN r.interim THEN 'interim' WHEN c.reviewed THEN 'reviewed' ELSE 'filed' END AS return_status,
            -- Given to a party for one leadership contestant, whose own return lists it again; or, before
            -- 2004, given to a candidate by a party, out of what the party had been given.
            (r.recipient_type = 'party' AND c.return_part IS NOT DISTINCT FROM '2b')
                OR contributor_type IS NOT DISTINCT FROM 'Registered parties' AS counted_elsewhere,
            c.source_file
        FROM raw.federal_contributions c
        JOIN federal_returns r USING (recipient_kind, recipient_id, recipient, period_end, return_name, reviewed, source_file)
        """,
    )


ONTARIO_RECIPIENTS = """CASE recipient_type
    WHEN 'Party' THEN 'party' WHEN 'Association' THEN 'riding_association' WHEN 'Candidate' THEN 'candidate'
    WHEN 'Leadership Contestant' THEN 'leadership_contestant'
    WHEN 'Nomination Contestant' THEN 'nomination_contestant'
    WHEN 'Third Party Advertiser' THEN 'third_party' END"""


def load_elections_ontario(con):
    """Contributions to Ontario parties, constituency associations, candidates and contestants.

    Held until Elections Ontario agrees to their reuse, and then in schema held (see common.shelf).
    """
    tables = {"CS": "ontario_contributions", "RTD": "ontario_contributions_early"}
    place = shelf(con, ONTARIO, "elections_ontario", raw=tables.values(), core=["donations"])
    for folder, table in tables.items():
        files = raw_files("elections_ontario", folder, "*.zip")
        if not files:
            print(f"note    donations.elections_ontario: no {folder} file, skipped")
            return
        with _unzipped(files[-1]) as csv:
            con.execute(f"""
                CREATE OR REPLACE TABLE {place.raw}.{table} AS
                SELECT "Contributor" AS contributor, "Recipient" AS recipient, "Recipient Type" AS recipient_type,
                    nullif("Electoral District", '-') AS district, "Party Abbreviation" AS party_code,
                    "Party Name" AS party, "Event" AS event, CAST("Year" AS INTEGER) AS year,
                    "Data Source" AS data_source, "Statement Type" AS statement_type,
                    try_cast(replace(replace("Amount", '$', ''), ',', '') AS DECIMAL(18, 2)) AS amount,
                    try_strptime("Deposit Date", '%B %d, %Y')::DATE AS deposit_date,
                    '{files[-1].name}' AS source_file
                FROM {_csv(csv)}
            """)
    replace_source(
        con,
        f"{place.core}.donations",
        ONTARIO,
        f"""
        WITH kept AS (
            SELECT *, CASE data_source WHEN 'Final' THEN 'reviewed' ELSE 'filed' END AS return_status
            FROM {place.raw}.ontario_contributions
            UNION ALL BY NAME
            SELECT *, 'interim' AS return_status FROM {place.raw}.ontario_contributions_early e
            -- A party may file nothing for an event in which it received only small amounts, so a
            -- missing return counts as not filed yet only for years in which none of its kind has
            -- filed. Candidates of a by-election file months before the parties do for that year.
            WHERE (year, recipient_type) NOT IN (SELECT (year, recipient_type) FROM {place.raw}.ontario_contributions)
        )
        SELECT 'ontario' AS level, {ONTARIO_RECIPIENTS} AS recipient_type, recipient, party,
            regexp_replace(district, '^\\d+ - ', '') AS district, event, year,
            make_date(year, 12, 31) AS period_end,
            -- The files do not say what kind of donor each is.
            'unknown' AS donor_class, deposit_date AS donation_date, amount, return_status,
            false AS counted_elsewhere, source_file
        FROM kept
        """,
    )


# Toronto's election days, by the year in the name of the file.
TORONTO_ELECTIONS = {"2018": "2018-10-22"}
# Published heading -> name in raw.toronto_contributions. The address and postal code are not read.
TORONTO_COLUMNS = {
    "Contributor's Name": "contributor",
    "Contribution Amount": "amount",
    "Contribution Returned": "returned",
    "Contribution Description": "kind",
    "Contribution Type": "kind",  # third-party advertisers
    "Contributor Type": "contributor_type",
    "Relationship to Candidate": "relationship",
    "Candidate's Name": "recipient",
    "Registrant Name/Organization Name": "recipient",
    "Office": "office",
    "Registered for:": "office",
    "Ward": "ward",
    "TDSB Ward No.": "ward",
    "School Board Ward No.": "ward",
}
TORONTO_TYPES = {
    "election_day": "DATE",
    "office": "VARCHAR",
    "recipient": "VARCHAR",
    "ward": "INTEGER",
    "contributor": "VARCHAR",
    "contributor_type": "VARCHAR",
    "relationship": "VARCHAR",
    "kind": "VARCHAR",
    "amount": "DECIMAL(18, 2)",
    "returned": "DECIMAL(18, 2)",
    "source_file": "VARCHAR",
}
SUMMARY = "Summary of Contributions"
THIRD_PARTY = "Third Party Advertiser"


def toronto_sheets(path):
    """(name of the workbook, rows) for each workbook in the City's archive."""
    with zipfile.ZipFile(path) as archive:
        for name in sorted(archive.namelist()):
            if name.lower().endswith((".xls", ".xlsx")):
                book = CalamineWorkbook.from_filelike(io.BytesIO(archive.read(name)))
                yield Path(name).name, book.get_sheet_by_index(0).to_python()


def toronto_contributions(path):
    """(rows for raw.toronto_contributions, the City's own {office: (contributions, amount)})."""
    day = TORONTO_ELECTIONS[first_match(r"20\d\d", path.name)]
    rows, printed = [], {}
    for name, sheet in toronto_sheets(path):
        if SUMMARY in name:
            printed = {row[0]: (row[1], row[2]) for row in sheet if isinstance(row[1], float)}
            continue
        start = next(i for i, row in enumerate(sheet) if str(row[0]).strip() == "Contributor's Name")
        columns = [TORONTO_COLUMNS.get(str(heading).strip()) for heading in sheet[start]]
        for cells in sheet[start + 1 :]:
            row = {
                column: cell.strip() if isinstance(cell, str) else cell
                for column, cell in zip(columns, cells, strict=True)
                if column
            }
            # A board without any contribution has a sentence in place of a row.
            if isinstance(row["amount"], float):
                row |= {"election_day": day, "source_file": name}
                rows.append([row.get(column) for column in TORONTO_TYPES])
    return rows, printed


def load_toronto(con):
    """Contributions of $100 or more to candidates for City Council and school boards, and to advertisers.

    The City publishes 2018 only. ``amount`` is what was received, as in the City's own totals, which the
    rows must add up to; ``returned`` is the part given back or paid to the City Clerk.
    """
    files = raw_files("toronto_open_data", "campaign_contributions", "*data*.zip")
    if not files:
        print("note    donations.toronto: no files, skipped")
        return
    rows = []
    for path in files:
        found, printed = toronto_contributions(path)
        office, amount = list(TORONTO_TYPES).index("office"), list(TORONTO_TYPES).index("amount")
        for name, (count, total) in printed.items():
            amounts = [row[amount] for row in found if row[office] == name]
            if (len(amounts), round(sum(amounts), 2)) != (count, round(total, 2)):
                raise ValueError(
                    f"{path.name}: {name} adds up to {sum(amounts):.2f}, not the printed {total:.2f}"
                )
        if unknown := {row[office] for row in found} - printed.keys():
            raise ValueError(f"{path.name} has no total for {unknown}")
        rows += found
    table_from_rows(con, "raw.toronto_contributions", TORONTO_TYPES, rows)
    replace_source(
        con,
        "core.donations",
        TORONTO,
        f"""
        SELECT 'toronto' AS level,
            CASE office WHEN '{THIRD_PARTY}' THEN 'third_party' ELSE 'candidate' END AS recipient_type,
            -- 'Roe, Jane' -> 'Jane Roe'. Advertisers are organizations, or people written the same way.
            CASE WHEN office = '{THIRD_PARTY}' THEN recipient
                ELSE regexp_replace(recipient, '^([^,]+), *(.+)$', '\\2 \\1') END AS recipient,
            'Ward ' || ward AS district, office, year(election_day) || ' municipal election' AS event,
            year(election_day) AS year, election_day AS period_end,
            CASE WHEN relationship IN ('Candidate', 'Spouse') THEN 'candidate'
                WHEN contributor_type = 'Individual' THEN 'individual'
                WHEN contributor_type = 'Corporation' THEN 'business'
                WHEN contributor_type = 'Trade Union' THEN 'union' ELSE 'unknown' END AS donor_class,
            amount, returned, 'filed' AS return_status, false AS counted_elsewhere, source_file
        FROM raw.toronto_contributions
        """,
    )


LOADERS = {
    "elections_canada": load_elections_canada,
    "elections_ontario": load_elections_ontario,
    "toronto": load_toronto,
}
