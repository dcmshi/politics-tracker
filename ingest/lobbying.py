"""Lobbying registers. Ontario's only for now: the federal and Toronto files are out of the
spiders' reach (see ACCESS_LOG.md).

A registration says whom a lobbyist means to contact, and about what. It is not a record of a
meeting and says nothing about the outcome. The lobbyists' own names stay in schema raw; their
addresses are not loaded.
"""

import re

import polars as pl

from ingest.common import raw_files, replace_source
from ingest.legislatures import _as_parquet, _html
from ingest.parsed import parsed_dicts

ONTARIO = "lobbying.ontario"

LOBBYIST_TYPES = {
    "Consultant Lobbyist": "consultant",
    "In-house Organization": "in_house_organization",
    "In-house Persons & Partnerships": "in_house_corporation",
}
# End of the id of each table cell that lists targets -> kind of target.
TARGET_CELLS = {
    "cellMinistersOfficesItems": "minister_office",
    "cellMinistriesItems": "ministry",
    "cellMPPItems": "member",
    "cellAgenciesItems": "agency",
}
# What is unknown about a registration that is on the list but has not been read in full.
NOT_READ = dict.fromkeys(("start_date", "goal", "subjects", "targets", "details_file"))
LIST_COLUMNS = ["lobbyist", "changed_date", "client", "organization", "lobbyist_type", "registration_id"]
REGISTRATION_COLUMNS = {
    "registration_id": str,
    "start_date": str,
    "goal": str,
    "subjects": pl.List(pl.String),
    "targets": pl.List(pl.Struct({"target_type": pl.String, "target": pl.String})),
    "details_file": str,
}


def _clean(text):
    return " ".join((text or "").split()) or None


def _ends(page, ending):
    """Every element whose id ends this way. Ids are the same on the three kinds of registration."""
    return page.xpath(f"//*[substring(@id, string-length(@id) - {len(ending) - 1}) = '{ending}']")


def _value(page, ending):
    for element in _ends(page, ending):
        if text := _clean(element.get("value") if element.tag == "input" else element.text_content()):
            return text
    return None


def _items(page, ending):
    """The lines of a list, which the site separates by line breaks or by semicolons."""
    lines = (part for cell in _ends(page, ending) for text in cell.itertext() for part in text.split(";"))
    # A dash stands for "none".
    return [line for line in dict.fromkeys(map(_clean, lines)) if line and line != "-"]


def list_rows(path):
    """Registrations on one saved page of results."""
    status = path.name.split("-")[0]
    for row in _html(path).xpath("//tr[@class='rgRow' or @class='rgAltRow']"):
        cells = [_clean(cell.text_content()) for cell in row.xpath("td")]
        yield {**dict(zip(LIST_COLUMNS, cells, strict=False)), "status": status, "source_file": path.name}


def registration(path):
    """One saved registration: its own fields, subjects and targets."""
    page = _html(path)
    number = _value(page, "lblRegistrationNumberValue")
    if number != path.stem:
        raise ValueError(f"{path.name} holds registration {number}")
    goals = [_clean(e.text_content()) for e in _ends(page, "txtGoalDescription")]
    return {
        "registration_id": number,
        "start_date": _value(page, "lblInitialFilingDateValue"),
        "goal": "\n".join(filter(None, dict.fromkeys(goals))) or None,
        "subjects": _items(page, "lblSubjectMatter"),
        "targets": [
            {"target_type": kind, "target": target}
            for ending, kind in TARGET_CELLS.items()
            for target in _items(page, ending)
        ],
        "details_file": path.name,
    }


def registration_rows(path):
    return [registration(path)]


def load_ontario(con):
    """Registrations in Ontario's lobbyists registry, with subjects and targets where read so far."""
    pages = raw_files("ontario_lobbyists", "list", "*.html")
    if not pages:
        print("note    lobbying.ontario: no files, skipped")
        return
    details = {
        row["registration_id"]: row
        for row in parsed_dicts(
            raw_files("ontario_lobbyists", "registrations", "*.html"), registration_rows, REGISTRATION_COLUMNS
        )
    }
    rows = [
        {**row, **details.get(row["registration_id"], NOT_READ)}
        for row in parsed_dicts(
            pages, list_rows, dict.fromkeys([*LIST_COLUMNS, "status", "source_file"], str)
        )
    ]
    unknown = {row["lobbyist_type"] for row in rows} - LOBBYIST_TYPES.keys()
    if unknown:
        raise ValueError(f"new types of lobbyist: {unknown}")
    # The list moves while it is read, so one registration can be on two pages.
    with _as_parquet(rows) as parquet:
        con.execute(f"""
            CREATE OR REPLACE TABLE raw.ontario_lobbyist_registrations AS
            SELECT * REPLACE (strptime(changed_date, '%m-%d-%Y')::DATE AS changed_date,
                try_cast(start_date AS DATE) AS start_date, CAST(goal AS VARCHAR) AS goal,
                CAST(details_file AS VARCHAR) AS details_file, CAST(subjects AS VARCHAR[]) AS subjects,
                CAST(targets AS STRUCT(target_type VARCHAR, target VARCHAR)[]) AS targets)
            FROM {parquet}
            QUALIFY row_number() OVER (PARTITION BY registration_id ORDER BY changed_date DESC, source_file) = 1
        """)
    kinds = " ".join(f"WHEN '{name}' THEN '{kind}'" for name, kind in LOBBYIST_TYPES.items())
    replace_source(
        con,
        "core.lobbying_registrations",
        ONTARIO,
        f"""
        SELECT 'ontario' AS level, registration_id,
            -- In-house lobbyists act for the organization itself.
            coalesce(client, organization) AS client,
            CASE lobbyist_type WHEN 'Consultant Lobbyist' THEN organization END AS lobbyist_firm,
            CASE lobbyist_type {kinds} END AS lobbyist_type,
            nullif(status, 'any') AS status, start_date, changed_date, goal,
            coalesce(details_file, source_file) AS source_file
        FROM raw.ontario_lobbyist_registrations
        """,
    )
    replace_source(
        con,
        "core.lobbying_subjects",
        ONTARIO,
        """SELECT 'ontario' AS level, registration_id, unnest(subjects) AS subject, details_file AS source_file
           FROM raw.ontario_lobbyist_registrations""",
    )
    replace_source(
        con,
        "core.lobbying_targets",
        ONTARIO,
        """SELECT level, registration_id, t.target_type, t.target, source_file FROM (
               SELECT 'ontario' AS level, registration_id, unnest(targets) AS t, details_file AS source_file
               FROM raw.ontario_lobbyist_registrations)""",
    )
    total = re.search(r"([\d,]+)\s*items in", " ".join(_html(pages[0]).itertext()).replace("\xa0", " "))
    found = con.execute(
        "SELECT count(*), count(details_file) FROM raw.ontario_lobbyist_registrations"
    ).fetchone()
    print(
        f"note    lobbying.ontario: {found[0]} registrations ({found[1]} in full); the site says {total and total[1]}"
    )


LOADERS = {"ontario": load_ontario}
