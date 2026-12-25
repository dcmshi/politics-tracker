"""Loaders for what the spiders read from official APIs and no other module covers.

apis.yaml lists every API looked at, and which of them the project uses.
"""

import json

import yaml

from ingest.common import ROOT, raw_files, replace_source, sql_path
from ingest.toronto import FILE_NAME, csv_files, read_csv

# --- Bank of Canada -----------------------------------------------------------


def load_interest_rates(con):
    """Monthly interest rates in percent -> core.reference_series, geography 'Canada'.

    Rates the market asks of the federal government, not what it pays on the debt it
    already has: most of that was borrowed at the rates of earlier years.
    """
    # The spider's own list says which code is which series.
    sources = yaml.safe_load((ROOT / "sources.yaml").read_text(encoding="utf-8"))
    names = {
        code: name for group in sources["bank_of_canada"]["groups"] for name, code in group["series"].items()
    }
    files = raw_files("bank_of_canada", "interest_rates", "*.json")
    if not files:
        print("note: no files in bank_of_canada/interest_rates, skipped")
        return
    rows = [
        (names[code], entry["d"], float(cell["v"]), path.name)
        for path in files
        for entry in json.loads(path.read_text(encoding="utf-8"))["observations"]
        for code, cell in entry.items()
        if code in names and cell.get("v")
    ]
    con.execute(
        "CREATE OR REPLACE TEMP TABLE rates (series VARCHAR, day DATE, value DOUBLE, source_file VARCHAR)"
    )
    con.executemany("INSERT INTO rates VALUES (?, ?, ?, ?)", rows)
    replace_source(
        con,
        "core.reference_series",
        "apis.interest_rates",
        "SELECT series, 'Canada' AS geography, day AS period_date, value, source_file FROM rates",
    )
    con.execute("DROP TABLE rates")


# --- Federal bills ------------------------------------------------------------


def load_bill_details(con):
    """LEGISinfo, one file per bill -> raw.legisinfo_bill_details.

    Has what the bill list leaves blank: the sponsor, and for a bill carried over from
    the session before, which bill it was. bill_id is that of core.bills. A carried-over
    bill has no first reading of its own, so introduced_date is then the earlier bill's.
    """
    folder = "bill_details"
    files = raw_files("parliament", folder, "*/*.json")
    if not files:
        print(f"note: no files in parliament/{folder}, skipped")
        return
    fields = {
        "Id": "BIGINT",
        "ParliamentNumber": "INTEGER",
        "SessionNumber": "INTEGER",
        "NumberCode": "VARCHAR",
        "SponsorPersonId": "BIGINT",
        "SponsorPersonName": "VARCHAR",
        "SponsorAffiliationTitleEn": "VARCHAR",
        "SponsorAffiliationRoleNameEn": "VARCHAR",
        "SponsorConstituencyNameEn": "VARCHAR",
        "PassedHouseFirstReadingDateTime": "VARCHAR",
        "PassedSenateFirstReadingDateTime": "VARCHAR",
        "ReinstatedFromBillDocumentId": "BIGINT",
    }
    columns = ", ".join(f"{name}: '{kind}'" for name, kind in fields.items())
    paths = ", ".join(sql_path(path) for path in files)
    # These files give plain Ottawa time. The bill lists give the same clock time as if it were
    # UTC, so a date cut from a list can be a day early.
    con.execute(f"""
        CREATE OR REPLACE TABLE raw.legisinfo_bill_details AS
        WITH bills AS (
            SELECT *, ParliamentNumber || '-' || SessionNumber || '/' || NumberCode AS bill_id,
                   least(left(PassedHouseFirstReadingDateTime, 10)::DATE,
                         left(PassedSenateFirstReadingDateTime, 10)::DATE) AS first_reading
            FROM read_json([{paths}], columns = {{{columns}}}, filename = true)
        )
        SELECT b.bill_id, nullif(trim(b.SponsorPersonName), '') AS sponsor,
               nullif(b.SponsorPersonId, 0) AS sponsor_id,
               nullif(trim(b.SponsorAffiliationRoleNameEn), '') AS sponsor_role,
               nullif(trim(b.SponsorAffiliationTitleEn), '') AS sponsor_title,
               nullif(trim(b.SponsorConstituencyNameEn), '') AS sponsor_riding,
               coalesce(b.first_reading, e.first_reading) AS introduced_date,
               e.bill_id AS carried_over_from,
               parse_filename(b.filename) AS source_file
        FROM bills b LEFT JOIN bills e ON e.Id = b.ReinstatedFromBillDocumentId
        ORDER BY ALL
    """)


# --- Toronto council meetings -------------------------------------------------

# An agenda item, "2016.EX16.25", is item 25 of the 16th meeting in the term of the body
# coded EX. These codes are of items that start in City Council itself: business,
# members' motions, bills and routine matters.
COUNCIL = "City Council"
COUNCIL_CODES = ("CC", "MM", "BL", "RM")
ITEM = r"^\d{4}\.([A-Z]+)(\d+)\."


def either(columns, *names):
    """SQL for a column the newer files spell differently from the older ones."""
    return f"coalesce({', '.join(f'"{name}"' for name in names if name in columns)})"


def column_names(con, files):
    return {row[0] for row in con.execute(f"DESCRIBE SELECT * FROM {read_csv(files)}").fetchall()}


def load_toronto_meetings(con):
    """The dates of council and committee meetings, and of the items voted on.

    raw.toronto_meetings has one row per meeting, planned ones included.
    raw.toronto_item_meetings dates the items in the voting record, which has no date for
    most City Council votes before November 2022. ``basis`` says how:
    'meeting'               the item's own number names the meeting that voted
    'next_council_meeting'  the item came from a committee; taken to be voted on at the first
                            council meeting to end after it. Wrong for items put off to later.
    A meeting can last days, so an item has a first and last possible day.
    """
    schedules, votes = csv_files("council_meeting_schedule"), csv_files("council_voting_record")
    interests = csv_files("council_declared_interests")
    if not schedules:
        return
    columns = column_names(con, schedules)
    con.execute(f"""
        CREATE OR REPLACE TABLE raw.toronto_meetings AS
        SELECT Term AS term, trim(Committee) AS body,
               CAST({either(columns, "MTG #", "MTGNum")} AS INTEGER) AS meeting_number,
               min(CAST("Date" AS DATE)) AS first_day, max(CAST("Date" AS DATE)) AS last_day,
               min(source_file) AS source_file
        FROM (SELECT *, {FILE_NAME} FROM {read_csv(schedules)})
        WHERE Committee IS NOT NULL GROUP BY ALL ORDER BY ALL
    """)
    if not votes:
        return
    declared = f"UNION ALL SELECT Term, trim(Committee), Item FROM {read_csv(interests)}" if interests else ""
    con.execute(f"""
        CREATE OR REPLACE TABLE raw.toronto_item_meetings AS
        WITH voted AS (
            SELECT Term AS term, trim(Committee) AS body, "Agenda Item #" AS agenda_item FROM {read_csv(votes)}
        ), items AS (
            SELECT *, regexp_extract(agenda_item, '{ITEM}', 1) AS code,
                   try_cast(regexp_extract(agenda_item, '{ITEM}', 2) AS INTEGER) AS meeting_number
            FROM (SELECT * FROM voted {declared})
        ), codes AS (  -- the committee behind each code, read from its own meetings
            SELECT term, code, body, count(*) AS uses FROM items
            WHERE body <> '{COUNCIL}' AND code NOT IN {COUNCIL_CODES} AND code <> '' GROUP BY ALL
        ), origins AS (
            SELECT i.term, i.body, i.agenda_item, i.meeting_number,
                   CASE WHEN i.code IN {COUNCIL_CODES} THEN '{COUNCIL}' ELSE coalesce(
                       (SELECT arg_max(c.body, (c.uses, c.body)) FROM codes c WHERE (c.term, c.code) = (i.term, i.code)),
                       (SELECT arg_max(c.body, (c.uses, c.body)) FROM codes c WHERE c.code = i.code)) END AS origin
            FROM (SELECT DISTINCT i.* FROM items i SEMI JOIN voted v USING (term, body, agenda_item)) i
        ), own AS (
            SELECT o.term, o.body, o.agenda_item, o.origin, m.meeting_number, m.first_day, m.last_day
            FROM origins o JOIN raw.toronto_meetings m
              ON (m.term, m.body, m.meeting_number) = (o.term, o.origin, o.meeting_number)
        )
        SELECT term, body, agenda_item, 'meeting' AS basis, meeting_number, first_day, last_day
        FROM own WHERE body = origin
        UNION ALL
        SELECT o.term, o.body, o.agenda_item, 'next_council_meeting', c.meeting_number, c.first_day, c.last_day
        FROM own o ASOF JOIN (SELECT * FROM raw.toronto_meetings WHERE body = '{COUNCIL}') c
          ON c.term = o.term AND c.last_day >= o.last_day
        WHERE o.body = '{COUNCIL}' AND o.origin <> '{COUNCIL}'
        ORDER BY ALL
    """)


def load_toronto_declared_interests(con):
    """Conflicts of interest that council and board members declared -> raw.toronto_declared_interests.

    The reasons can name a member's relatives or employer: kept in raw, never exported.
    """
    files = csv_files("council_declared_interests")
    if not files:
        return
    con.execute(f"""
        CREATE OR REPLACE TABLE raw.toronto_declared_interests AS
        SELECT Term AS term, concat_ws(' ', trim("First Name"), trim("Last Name")) AS person_name,
               trim(Committee) AS body, Item AS agenda_item, trim("Item Title") AS title,
               try_cast(left("Verbal Declaration Date", 10) AS DATE) AS declared_date,
               trim("Verbal Declaration") AS reason,
               try_cast(left("Receive Date", 10) AS DATE) AS written_date, {FILE_NAME}
        FROM {read_csv(files)}
        ORDER BY ALL
    """)


LOADERS = {
    "interest_rates": load_interest_rates,
    "bill_details": load_bill_details,
    "toronto_meetings": load_toronto_meetings,
    "toronto_declared_interests": load_toronto_declared_interests,
}
