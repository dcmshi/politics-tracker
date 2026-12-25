"""Federal politicians: bills, House of Commons votes, expenses and pay."""

import csv
import xml.etree.ElementTree as ET
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

import polars as pl

from ingest.common import ROOT, made_by_another, raw_files, replace_source, sql_path
from ingest.parsed import parsed_rows

SEED_PAY = ROOT / "ingest" / "seeds" / "politician_pay.csv"


def _relative(path):
    """Path as stored in source_file: relative to the project, forward slashes."""
    return path.relative_to(ROOT).as_posix()


def _file_list(paths):
    """A SQL list literal of file paths for read_csv."""
    return "[" + ", ".join(sql_path(p) for p in paths) + "]"


@contextmanager
def _as_parquet(rows):
    """Write dicts to a temporary Parquet file and yield its path as SQL.

    Much faster than row-by-row inserts for the several hundred thousand
    ballots, and DuckDB cannot read a polars frame without pyarrow.
    """
    with TemporaryDirectory() as folder:
        path = Path(folder) / "rows.parquet"
        pl.DataFrame(rows, infer_schema_length=None).write_parquet(path)
        yield f"read_parquet({sql_path(path)})"


# --- Bills --------------------------------------------------------------------

BILL_STAGE_DATES = [
    "PassedHouseFirstReadingDateTime",
    "PassedHouseSecondReadingDateTime",
    "PassedHouseThirdReadingDateTime",
    "PassedSenateFirstReadingDateTime",
    "PassedSenateSecondReadingDateTime",
    "PassedSenateThirdReadingDateTime",
    "ReceivedRoyalAssentDateTime",
]


def ottawa_day(column):
    """SQL for the day of an instant in LEGISinfo's bill lists.

    The lists write Ottawa clock time as if it were UTC and then give it Ottawa's offset: midnight on
    December 4 is "2015-12-03T19:00:00-05:00". The day of the instant in UTC is the day in Ottawa,
    as the files of single bills confirm.
    """
    return f"make_timestamp(epoch_us({column}::TIMESTAMPTZ))::DATE"


def load_bills(con):
    """LEGISinfo bill list. One file per session, one row per bill in a session.

    The list leaves the sponsor blank; it comes from the file of each bill, which
    apis.bill_details has read into raw.legisinfo_bill_details. So does the first reading
    of a bill carried over from the session before, which only the earlier bill has.
    """
    files = raw_files("parliament", "bills", "*.json")
    if not files:
        print("note    parliament.bills: no bill list found, skipped")
        return
    dates = ", ".join(map(ottawa_day, BILL_STAGE_DATES))
    columns = ", ".join(
        f"{c}: '{t}'"
        for c, t in [
            (c, "VARCHAR")
            for c in [
                "NumberCode",
                "LongTitleEn",
                "ShortTitleEn",
                "StatusNameEn",
                "BillDocumentTypeNameEn",
                "SponsorPersonName",
                *BILL_STAGE_DATES,
            ]
        ]
        + [("ParliamentNumber", "INTEGER"), ("SessionNumber", "INTEGER")]
    )
    con.execute(f"""
        CREATE OR REPLACE TABLE raw.legisinfo_bills AS
        SELECT * EXCLUDE (filename),
               'data/raw/parliament/bills/' || parse_filename(filename) AS source_file
        FROM read_json({_file_list(files)}, columns = {{{columns}}}, filename = true)
    """)
    details = "raw.legisinfo_bill_details"
    if not raw_files("parliament", "bill_details", "*/*.json") or not made_by_another(con, details):
        print("note    parliament.bills: the files of single bills are not loaded, so no sponsors")
        details = "(SELECT NULL AS bill_id, NULL AS sponsor, NULL::DATE AS introduced_date WHERE false)"
    replace_source(
        con,
        "core.bills",
        "parliament.bills",
        f"""
        WITH bills AS (
            SELECT *, ParliamentNumber || '-' || SessionNumber || '/' || NumberCode AS bill_id
            FROM raw.legisinfo_bills
        )
        SELECT 'federal' AS level, bill_id,
               ParliamentNumber || '-' || SessionNumber AS session,
               NumberCode AS number,
               -- The short title is the name people know; many bills have none.
               coalesce(nullif(trim(ShortTitleEn), ''), trim(LongTitleEn)) AS title,
               BillDocumentTypeNameEn AS bill_type,
               coalesce(details.sponsor, nullif(trim(SponsorPersonName), '')) AS sponsor,
               StatusNameEn AS status,
               -- First reading in whichever chamber the bill started in.
               coalesce(least({ottawa_day("PassedHouseFirstReadingDateTime")},
                              {ottawa_day("PassedSenateFirstReadingDateTime")}),
                        details.introduced_date) AS introduced_date,
               -- The file's own "latest event" date is always the 0001-01-01
               -- placeholder, so use the latest stage the bill has passed.
               greatest({dates}) AS latest_date,
               bills.source_file
        FROM bills LEFT JOIN {details} AS details USING (bill_id)
    """,
    )


# --- Votes and ballots --------------------------------------------------------


def _records(path, tag):
    """Each <tag> element of an XML file as a dict of child tag -> text."""
    return [
        {child.tag: (child.text or "").strip() or None for child in element}
        for element in ET.parse(path).getroot().iter(tag)
    ]


def _vote_id(record):
    return f"{record['ParliamentNumber']}-{record['SessionNumber']}/{record['DecisionDivisionNumber']}"


def _integer(text):
    """Vote totals are blank for one 42-1 vote (number 871); keep those NULL."""
    return int(text) if text else None


def load_votes(con):
    """House of Commons recorded votes. One row per vote, one file per session."""
    rows = [
        {
            "vote_id": _vote_id(r),
            "session": f"{r['ParliamentNumber']}-{r['SessionNumber']}",
            "vote_date": r["DecisionEventDateTime"][:10],
            "subject": r["DecisionDivisionSubject"],
            "bill_number": r.get("BillNumberCode"),
            "result": r["DecisionResultName"],
            "yeas": _integer(r["DecisionDivisionNumberOfYeas"]),
            "nays": _integer(r["DecisionDivisionNumberOfNays"]),
            "source_file": _relative(path),
        }
        for path in raw_files("parliament", "votes", "*.xml")
        for r in _records(path, "Vote")
    ]
    if not rows:
        print("note    parliament.votes: no vote lists found, skipped")
        return
    with _as_parquet(rows) as table:
        replace_source(
            con,
            "core.votes",
            "parliament.votes",
            f"""
            SELECT 'federal' AS level, 'House of Commons' AS body,
                   * REPLACE (vote_date::DATE AS vote_date)
            FROM {table}
        """,
        )


# A few paired MPs voted anyway and are published as Yea or Nay with the paired
# flag also set. The House counts them in its totals, so the vote value decides.
BALLOTS = {"Yea": "yes", "Nay": "no", "Paired": "paired"}


BALLOT_COLUMNS = {
    "vote_id": str,
    "person_name": str,
    "party": str,
    "district": str,
    "ballot": str,
    "source_file": str,
}


def _ballot_rows(path):
    for r in _records(path, "VoteParticipant"):
        yield {
            "vote_id": _vote_id(r),
            "person_name": f"{r['PersonOfficialFirstName']} {r['PersonOfficialLastName']}",
            "party": r.get("CaucusShortName"),
            "district": r.get("ConstituencyName"),
            "ballot": BALLOTS.get(r.get("VoteValueName"), "other"),
            "source_file": _relative(path),
        }


def load_ballots(con):
    """How each MP voted. One file per vote, one row per MP who voted or was paired.

    The House does not list absent MPs, so no ballot is ever "absent".
    """
    files = raw_files("parliament", "ballots", "*/*.xml")
    if not files:
        print("note    parliament.ballots: no ballot files found, skipped")
        return
    rows = parsed_rows(files, _ballot_rows, BALLOT_COLUMNS)
    replace_source(
        con, "core.vote_ballots", "parliament.ballots", f"SELECT 'federal' AS level, * FROM {rows}"
    )


# --- MPs' expenses ------------------------------------------------------------


def load_commons_expenses(con):
    """Members' Expenditures summary. One row per MP, riding and quarter.

    Amounts are for the quarter alone, not cumulative: within a fiscal year
    77% of members report lower salaries in Q3 than in Q2, which a running
    total could not do. Negative amounts are kept as published.

    The year in a file name is the one the fiscal year ENDS in: 2026-1 is
    April-June 2025. That file is the first to list MPs elected on 28 April
    2025, and 2025-4 still has the old ridings.
    """
    files = raw_files("commons_expenses", "summary", "members-summary-*.csv")
    if not files:
        print("note    parliament.commons_expenses: no quarterly files found, skipped")
        return
    # Names come as "Carney,  Right Hon. Mark". The split first/last name lets
    # queries match MPs to core.vote_ballots, which has "Mark Carney".
    con.execute(f"""
        CREATE OR REPLACE TABLE raw.commons_member_expenses AS
        WITH published AS (
            SELECT regexp_replace(trim(Name), '\\s+', ' ', 'g') AS person_name,
                   trim(Constituency) AS constituency, trim(Caucus) AS caucus,
                   Salaries, Travel, Hospitality, Contracts,
                   regexp_extract(filename, '(\\d{{4}})-(\\d)\\.csv$', ['year', 'quarter']) AS label,
                   'data/raw/commons_expenses/summary/' || parse_filename(filename) AS source_file
            FROM read_csv({_file_list(files)}, header = true, filename = true)
        )
        SELECT person_name,
               regexp_replace(split_part(person_name, ', ', 2), '^(Right )?Hon\\. ', '') AS first_name,
               split_part(person_name, ', ', 1) AS last_name,
               * EXCLUDE (person_name, label),
               (make_date(label.year::INTEGER - 1, 4, 1)
                   + to_months(3 * (label.quarter::INTEGER - 1)))::DATE AS period_start,
               (period_start + INTERVAL 3 MONTH - INTERVAL 1 DAY)::DATE AS period_end
        FROM published
    """)
    replace_source(
        con,
        "core.expenses",
        "parliament.commons_expenses",
        """
        SELECT 'federal' AS level, person_name,
               -- "Vacant" rows are riding offices kept open between MPs.
               CASE WHEN person_name = 'Vacant' THEN 'other' ELSE 'mp' END AS role,
               'House of Commons' AS organization,
               constituency AS district, caucus AS party, period_start, period_end,
               -- "Salaries" pays the MP's employees, not the MP.
               CASE category WHEN 'Salaries' THEN 'staff_salaries' ELSE lower(category) END AS category,
               amount, source_file
        FROM raw.commons_member_expenses
        UNPIVOT (amount FOR category IN (Salaries, Travel, Hospitality, Contracts))
    """,
    )


# The site has two layouts each for travel and hospitality, so several published
# column names can feed one field. The first one present is used.
DETAIL_FIELDS = {
    "start_date": ["Travel start date", "Date"],
    "end_date": ["Travel end date", "Date"],
    "supplier": ["Supplier"],
    "description": ["Purpose of Travel", "Purpose of Hospitality", "Description"],
    "location": ["Location", "Places Visited", "Destination"],
    "traveller_type": ["Traveller Type"],
    "claim": ["Claim"],
    # Where both exist, Total is the whole claim repeated on each supplier's line.
    "amount": ["Amount", "Total"],
}


DETAIL_COLUMNS = {
    "kind": str,
    "person_name": str,
    "quarter": str,
    **dict.fromkeys(DETAIL_FIELDS, str),
    "source_file": str,
}


def _detail_rows(path):
    """The costed lines of one MP's detail report. The folders are named by kind, then quarter."""
    kind = path.parent.parent.name
    with open(path, encoding="utf-8-sig", newline="") as handle:
        # First line: "Members – Detailed Travel Expenditures Report – Yip, Jean – Q1 2026"
        title = next(csv.reader(handle))[0].split(" – ")
        lines = [
            {
                field: next((line[c].strip() or None for c in names if c in line), None)
                for field, names in DETAIL_FIELDS.items()
            }
            for line in csv.DictReader(handle)
        ]
    # A travel claim is one line with the cost followed by one line per leg
    # with the purpose, places and traveller, so take those from its first leg.
    legs = {}
    for line in lines:
        if line["amount"] is None:
            legs.setdefault(line["claim"], line)
    for line in lines:
        if line["amount"] is None:
            continue
        leg = legs.get(line["claim"], {}) if line["claim"] else {}
        filled = {field: value if value is not None else leg.get(field) for field, value in line.items()}
        yield {
            "kind": kind,
            "person_name": title[-2].strip(),
            "quarter": path.parent.name,
            **filled,
            "source_file": _relative(path),
        }


def load_commons_expense_details(con):
    """Line items behind the Members' Expenditures summary, for downloaded quarters.

    One row per claim or invoice, in raw.commons_expense_details only: the
    summary already in core.expenses contains the same money.
    """
    files = [
        path
        for kind in ["travel", "hospitality", "contract"]
        for path in raw_files("commons_expenses", kind, "*/*.csv")
    ]
    if not files:
        print("note    parliament.commons_expense_details: no detail files found, skipped")
        return
    con.execute(f"""
        CREATE OR REPLACE TABLE raw.commons_expense_details AS
        SELECT * REPLACE (start_date::DATE AS start_date, end_date::DATE AS end_date,
                          amount::DOUBLE AS amount)
        FROM {parsed_rows(files, _detail_rows, DETAIL_COLUMNS)}
    """)


# --- Travel and hospitality of ministers, their staff and senior officials ------

# The publisher's groups: MPSES = ministers, parliamentary secretaries and their
# staff; SLE = senior level employees. MPSES mixes several roles and older rows
# have no group, so the job title decides those. SLE is always an official:
# "Minister (Political Affairs)" there is a diplomatic rank.
DISCLOSURE_ROLE = r"""
    CASE
        WHEN disclosure_group ILIKE 'sle%' THEN 'official'
        WHEN regexp_matches(title_en, '^(former |acting )?((deputy )?prime )?minister([ ,(-]|$)', 'i')
          OR regexp_matches(title_en, '^(president of the (treasury board|(king|queen).s privy council)|secretary of state)', 'i')
          OR disclosure_group ILIKE 'minister' THEN 'minister'
        WHEN regexp_matches(title_en, '^(parliamentary secretary|member of parliament)', 'i')
         AND title_en NOT ILIKE '%assistant%' THEN 'mp'
        WHEN regexp_matches(title_en, 'chief of staff|press secretary|special assistant|parliamentary affairs', 'i')
            THEN 'staff'
        -- Some agencies file their heads and board members under MPSES.
        WHEN disclosure_group ILIKE 'mpses'
         AND NOT regexp_matches(title_en, '^(acting |interim |a/)?(chief executive officer|ceo$|board member|council member|chair|executive director|member of nsicop|(assistant |associate )?deputy minister)', 'i')
            THEN 'staff'
        ELSE 'official'
    END
"""


def _load_disclosure(con, folder, category, columns, description, same_claim):
    """Load one proactive-disclosure file: one row per trip or event.

    ``same_claim`` lists the columns that identify a claim when its reference
    number is ignored. The "-nil" files only list departments with nothing to
    report, so they are not read.
    """
    name = f"parliament.{folder}"
    files = [p for p in raw_files("canada_open_data", folder, "*.csv") if "-nil" not in p.name]
    if not files:
        print(f"note    {name}: no file found, skipped")
        return
    text_columns = ["ref_number", "disclosure_group", "title_en", "name", *columns, "owner_org"]
    con.execute(f"""
        CREATE OR REPLACE TABLE raw.{folder} AS
        SELECT {", ".join(f"nullif(trim({c}), '') AS {c}" for c in text_columns)},
               start_date::DATE AS start_date, end_date::DATE AS end_date,
               total::DOUBLE AS total,
               -- "English | French"
               trim(split_part(owner_org_title, ' | ', 1)) AS organization,
               'data/raw/canada_open_data/{folder}/' || parse_filename(filename) AS source_file
        FROM read_csv({_file_list(files)}, header = true, all_varchar = true, filename = true,
                      quote = '"', escape = '"')
    """)
    replace_source(
        con,
        "core.expenses",
        name,
        f"""
        SELECT 'federal' AS level, name AS person_name, {DISCLOSURE_ROLE} AS role,
               title_en AS title, organization,
               -- Disclosure began in 2003; a few dates are typing errors such as
               -- year 0206 or 3013, or end before they start. Leave those blank.
               CASE WHEN start_date >= DATE '2003-01-01' THEN start_date END AS period_start,
               CASE WHEN start_date >= DATE '2003-01-01'
                     AND end_date BETWEEN start_date AND start_date + INTERVAL 1 YEAR
                    THEN end_date END AS period_end,
               '{category}' AS category, {description} AS description, total AS amount, source_file
        FROM raw.{folder}
        -- Zero and blank totals are "nothing to report" notices.
        WHERE coalesce(total, 0) <> 0
        -- Departments sometimes file one claim twice under two reference numbers.
        -- Rows with no name are all kept, as they may be different people.
        QUALIFY name IS NULL
             OR row_number() OVER (PARTITION BY owner_org, name, start_date, end_date, total,
                                   {same_claim} ORDER BY ref_number, title_en, disclosure_group) = 1
    """,
    )


def load_travel_expenses(con):
    """Federal proactive disclosure of travel. One row per trip."""
    costs = ["airfare", "other_transport", "lodging", "meals", "other_expenses"]
    _load_disclosure(
        con,
        "travel_expenses",
        "travel",
        columns=["purpose_en", "destination_en", *costs],
        description="purpose_en",
        same_claim=", ".join(["purpose_en", "destination_en", *costs]),
    )


def load_hospitality_expenses(con):
    """Federal proactive disclosure of hospitality. One row per event."""
    details = ["description_en", "location_en", "vendor_en", "employee_attendees", "guest_attendees"]
    _load_disclosure(
        con,
        "hospitality_expenses",
        "hospitality",
        columns=details,
        description="description_en",
        same_claim=", ".join(details),
    )


# --- Pay ----------------------------------------------------------------------


def load_politician_pay(con):
    """Hand-checked salary rates, one row per role and effective date.

    Roles ending in "_additional" are paid on top of the MP allowance.
    """
    con.execute(f"""
        CREATE OR REPLACE TABLE raw.politician_pay AS
        SELECT * FROM read_csv({sql_path(SEED_PAY)}, header = true, columns = {{
            level: 'VARCHAR', role: 'VARCHAR', effective_date: 'DATE',
            annual_salary: 'DOUBLE', source_url: 'VARCHAR', note: 'VARCHAR'}})
    """)


LOADERS = {
    "bills": load_bills,
    "votes": load_votes,
    "ballots": load_ballots,
    "commons_expenses": load_commons_expenses,
    "commons_expense_details": load_commons_expense_details,
    "travel_expenses": load_travel_expenses,
    "hospitality_expenses": load_hospitality_expenses,
    "politician_pay": load_politician_pay,
}
