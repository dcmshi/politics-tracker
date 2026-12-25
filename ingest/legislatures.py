"""Ontario Legislative Assembly, Senate of Canada, politicians' pay rules and
Toronto's audited yearly finances (Financial Information Return)."""

import csv
import io
import re
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict
from contextlib import contextmanager
from datetime import date, datetime
from functools import cached_property
from pathlib import Path
from tempfile import TemporaryDirectory

import lxml.html
import polars as pl

from ingest.common import ROOT, first_match, full_match, raw_files, replace_source, sql_path
from ingest.parsed import parsed_dicts, parsed_rows

# --- Helpers ------------------------------------------------------------------


def _relative(path):
    """Path as stored in source_file: relative to the project, forward slashes."""
    return path.relative_to(ROOT).as_posix()


@contextmanager
def _as_parquet(rows):
    """Write dicts to a temporary Parquet file and yield its path as SQL."""
    with TemporaryDirectory() as folder:
        path = Path(folder) / "rows.parquet"
        pl.DataFrame(rows, infer_schema_length=None).write_parquet(path)
        yield f"read_parquet({sql_path(path)})"


def _save_raw(con, table, rows):
    """Replace a raw.* table with a list of dicts."""
    with _as_parquet(rows) as parquet:
        con.execute(f"CREATE OR REPLACE TABLE raw.{table} AS SELECT * FROM {parquet}")


def _html(path):
    """Parse a saved page. Every page is UTF-8, though not all of them say so."""
    root = lxml.html.fromstring(path.read_bytes(), parser=lxml.html.HTMLParser(encoding="utf-8"))
    # Scripts would otherwise show up in text_content().
    for element in root.xpath("//script|//style"):
        element.drop_tree()
    return root


def _text(element):
    return " ".join(element.text_content().split())


def _table_rows(table):
    return [[_text(cell) for cell in row.xpath("./th|./td")] for row in table.xpath(".//tr")]


def _money(text):
    """'-$1,821.90' -> -1821.9. Blank, '*' and 'N/A' cells -> None."""
    cleaned = re.sub(r"[$,\s]", "", text or "")
    return float(cleaned) if re.fullmatch(r"-?\d+(\.\d+)?", cleaned) else None


def _required(record, name):
    """A field that every record must have; an error if it is blank."""
    value = record.get(name)
    if value is None:
        raise ValueError(f"no {name} in {record}")
    return value


def _long_date(text):
    """'November 28, 2022' -> date, or None."""
    try:
        return datetime.strptime(text, "%B %d, %Y").date()
    except ValueError:
        return None


def _iso_date(text):
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _first_last(name):
    """'Clark, Hon. Steve' -> 'Steve Clark', the form used by the vote tables."""
    last, _, first = name.partition(", ")
    return f"{re.sub(r'^Hon. ', '', first)} {last}".strip()


# --- Ontario members ----------------------------------------------------------


def _member_periods(path, section, heading):
    """(label, start, end) rows of one history section of a member page.

    ``heading`` is the XPath, from a row, of a string saying what
    the period is about. End is None while the period is still running.
    """
    periods = []
    for row in _html(path).xpath(
        f'//*[starts-with(@id, "collapsemember-{section}")]//div[contains(@class, "views-row")]'
    ):
        dates = [date.fromisoformat(time.get("datetime")[:10]) for time in row.xpath(".//time")]
        label = " ".join(row.xpath(heading).split())
        periods.append((label, dates[0], dates[1] if len(dates) > 1 else None))
    return periods


def _member_rows(path):
    """One dict per stretch of time an MPP held one riding for one party.

    The page lists ridings per Parliament and party affiliations separately;
    a row is the overlap of the two. Consecutive periods share a date: a
    member who left a caucus on 10 March ends and starts a row that day.
    """
    name = _text(_html(path).xpath("//h1")[0]).removeprefix("Hon. ")
    ridings = _member_periods(path, "riding", "concat(preceding::h4[1], '|', .//h5)")
    parties = _member_periods(path, "party", "string(.//p/text())")
    rows = []
    for place, riding_start, riding_end in ridings:
        riding, parliament = place.split("|")
        for party, party_start, party_end in parties:
            start = max(riding_start, party_start)
            end = min((d for d in (riding_end, party_end) if d), default=None)
            if end is None or start < end:
                rows.append(
                    {
                        "slug": path.stem,
                        "person_name": name,
                        "parliament": int(first_match(r"^\d+", parliament)),
                        "riding": riding,
                        "party": party,
                        "start_date": start,
                        "end_date": end,
                        "source_file": _relative(path),
                    }
                )
    return rows


MEMBER_COLUMNS = {
    "slug": str,
    "person_name": str,
    "parliament": int,
    "riding": str,
    "party": str,
    "start_date": date,
    "end_date": date,
    "source_file": str,
}

# Dashes and apostrophes are typed differently on every page.
PLAIN_MARKS = str.maketrans("–—’", "--'")
# Names misspelled in a whole session's divisions.
MISPRINTS = {"Balkisoon": "Balkissoon", "Cuzzeto": "Cuzzetto", "Elliot": "Elliott", "DiCocco": "Di Cocco"}


class _Members:
    """Finds an MPP's full name, riding and party on a given day.

    Loaders that need it read the member pages themselves, so they do not
    depend on ola_members having run first.
    """

    def __init__(self):
        self.rows = parsed_dicts(raw_files("reports", "ola_members", "*.html"), _member_rows, MEMBER_COLUMNS)
        self.by_slug = defaultdict(list)
        self.by_name = defaultdict(list)
        for row in self.rows:
            self.by_slug[row["slug"]].append(row)
            self.by_name[row["person_name"]].append(row)

    @staticmethod
    def latest(rows, day):
        """One member's row that started last, up to a day, or None.

        On the day of a change the new riding or party applies. The member
        may have left since; `sitting` leaves those out.
        """
        return max((r for r in rows if r["start_date"] <= day), key=lambda r: r["start_date"], default=None)

    def sitting(self, day):
        """The current row of every MPP in office on a day."""
        rows = filter(None, (self.latest(member, day) for member in self.by_slug.values()))
        return [r for r in rows if r["end_date"] is None or day <= r["end_date"]]

    @cached_property
    def _by_day(self):
        """{day: [(name in plain marks, row) of every MPP in office]}, for the days asked for."""
        return {}

    def identify(self, printed, day):
        """The member row for a name as printed in a division, or None.

        Divisions print last names only, and MPPs who share one as
        'Smith (Bay of Quinte)'. Only a name that fits exactly one MPP
        sitting that day counts.
        """
        last, printed_riding = full_match(r"(.+?)(?: \((.+)\))?", printed.translate(PLAIN_MARKS)).groups()
        last = MISPRINTS.get(last, last)
        last = last[0].upper() + last[1:]
        if day not in self._by_day:
            self._by_day[day] = [
                (row["person_name"].translate(PLAIN_MARKS), row) for row in self.sitting(day)
            ]
        found = []
        for name, row in self._by_day[day]:
            # Kusendova was later printed as Kusendova-Bashta.
            if name.endswith(f" {last}") or f" {last}-" in name:
                found.append(row)
        if printed_riding:
            found = [r for r in found if r["riding"].translate(PLAIN_MARKS) == printed_riding]
        return found[0] if len(found) == 1 else None

    def identify_all(self, printed, day):
        """[(name, member row or None)] for one printed cell, which can hold two names run together."""
        member = self.identify(printed, day)
        words = printed.split(" ")
        if member is None:
            for place in range(1, len(words)):
                pair = [" ".join(words[:place]), " ".join(words[place:])]
                found = [self.identify(name, day) for name in pair]
                if all(found):
                    return list(zip(pair, found, strict=True))
        return [(printed, member)]


def load_ola_members(con):
    """MPPs who sat in the Legislative Assembly of Ontario since 1995 (36th Parliament).

    raw.ola_members has one row per member, Parliament, riding and party, with
    dates. Parliaments before the 36th appear only for members who also sat later,
    so they are not complete. end_date is NULL for sitting members.
    """
    members = _Members()
    if not members.rows:
        print("note    legislatures.ola_members: no member pages found, skipped")
        return
    _save_raw(con, "ola_members", members.rows)


# --- Ontario bills ------------------------------------------------------------

BILL_FILE = re.compile(r"parliament-(\d+)--session-(\d+)--bill-(\w+)\.html")


def _bill_type(number, sponsor_office):
    """The page does not state a type. Private bills are numbered Pr1, Pr2, ...
    and only government bills show the sponsor's office, e.g. (Minister of Health)."""
    if number.startswith("Pr"):
        return "Private Bill"
    return "Government Bill" if sponsor_office else "Private Member's Public Bill"


BILL_COLUMNS = {
    **dict.fromkeys(
        (
            "bill_id",
            "session",
            "number",
            "title",
            "bill_type",
            "sponsor",
            "co_sponsors",
            "sponsor_office",
            "status",
        ),
        str,
    ),
    "introduced_date": date,
    "latest_date": date,
    "source_file": str,
}


def _bill_rows(path):
    return [_bill_record(path)]


def _bill_record(path):
    parliament, session, number = full_match(BILL_FILE, path.name).groups()
    number = number.replace("pr", "Pr")
    page = _html(path)
    heading = _text(page.xpath('//h1[contains(@class, "bill-title")]')[0])
    sponsors = [_text(p) for p in page.xpath('//div[contains(@class, "bill-sponsors")]//p')]
    # "Clark, Steve (Minister of X)"; some first names have brackets of their
    # own, "Stevens, Jennifer (Jennie)", so the office must be spelled out.
    office = (
        re.search(
            r"\(([^)]*(?:Minister|Premier|President|Leader|Attorney|Solicitor|Treasurer)[^)]*)\)", sponsors[0]
        )
        if sponsors
        else None
    )
    names = [_first_last(s.replace(office.group(0), "").strip() if office else s) for s in sponsors]
    # Newest event first. The page lists every step of the bill, in rows of date,
    # stage, event, outcome and committee. Before the 42nd Parliament the event and
    # its outcome are one column. (Some pages leave out the headings.)
    events = [
        (day, row[1], row[2], row[3] if len(row) == 5 else "-")
        for table in page.xpath('//div[contains(@class, "bill-status-tab")]//table')
        for row in _table_rows(table)
        if len(row) in (4, 5) and (day := _long_date(row[0]))
    ]
    dates = [day for day, *_ in events]
    first_reading = [day for day, stage, *_ in events if stage == "First Reading"]
    status = None
    # A few procedural notes have no stage ("-") and say nothing about status.
    staged = [event for event in events if event[1] != "-"]
    if staged:
        _, stage, event, outcome = staged[0]
        status = event if stage == "Royal Assent" else f"{stage}: {event}"
        status += f" - {outcome}" if outcome != "-" else ""
    return {
        "bill_id": f"{parliament}-{session}/{number}",
        "session": f"{parliament}-{session}",
        "number": number,
        "title": re.sub(r"^Bill \w+, ", "", heading),
        "bill_type": _bill_type(number, office),
        "sponsor": names[0] if names else None,
        "co_sponsors": "; ".join(names[1:]) or None,
        "sponsor_office": office.group(1) if office else None,
        "status": status,
        "introduced_date": min(first_reading, default=None),
        "latest_date": max(dates, default=None),
        "source_file": _relative(path),
    }


def load_ola_bills(con):
    """Bills before the Legislative Assembly of Ontario since 1995 (36th Parliament).

    One saved page per bill. raw.ola_bills also keeps co-sponsors and the
    sponsoring minister's office, which core.bills has no column for.
    """
    files = raw_files("reports", "ola_bills", "*.html")
    if not files:
        print("note    legislatures.ola_bills: no bill pages found, skipped")
        return
    con.execute(
        f"CREATE OR REPLACE TABLE raw.ola_bills AS SELECT * FROM {parsed_rows(files, _bill_rows, BILL_COLUMNS)}"
    )
    replace_source(
        con,
        "core.bills",
        "legislatures.ola_bills",
        """
        SELECT 'ontario' AS level, * EXCLUDE (co_sponsors, sponsor_office) FROM raw.ola_bills
    """,
    )


# --- Ontario recorded votes ---------------------------------------------------

SESSION = re.compile(r"/parliament-(\d+)/session-(\d+)/")
DIVISION_COUNTS = re.compile(r"Ayes (\d+), Nays (\d+)")
SUBJECT_START = re.compile(
    r"^(First|Second|Third) Reading of|^Motion (for|that|by|relating)|^Amendment|\bmoved\b|^On motion|^Bill \w+ ?,"
    r"|^Private Members.{0,3} Notice|^Opposition Day|^The Order of the Day|^The (main motion|amendment)\b"
    r"|^((The|On a) )?deferred vote\b|^The question having been put on\b|^Government Order\b|\bthe motion for (first|second|third) reading of",
    re.I,
)
PROCEDURE = re.compile(
    r"^(The question (was|being|having)|The motion having been put|Debate arose|Pursuant to|A debate|The House|During|Deferred Votes|Orders of the Day|And "
    r"after|Vote deferred|\d+:\d\d|Resolved)",
    re.I,
)
RESULT = re.compile(r"\b(carried|lost|passed|defeated|negatived) o[nf] the following division", re.I)
OUTCOMES = {"carried": "Carried", "passed": "Carried"}  # any other word: Lost

# Pages before August 2022 print a division as plain rows: "AYES / POUR - 45",
# rows of last names, "NAYS / CONTRE - 17", rows of last names.
SIDE = re.compile(r"^(AYES|NAYS)\b[^\d]*?(?:[-–—]\s*(\d+)|(Continued|Suite)|$)", re.I)
TOTALS = re.compile(r"^Ayes\s*[-–—]\s*(\d+)\W+Nays\s*[-–—]\s*(\d+)", re.I)  # without names
LAST_NAME = re.compile(r"[^\W\d][\w'’.\-– ]{1,40}(?: ?\([^()]+\))?")
# "The deferred vote on the motion for Third Reading of Bill 81, ... was carried
# on the following division": the subject is between the two.
LEAD_IN = re.compile(
    r"^(?:(?:(?:The |On a )?deferred vote|The question having been put|A debate arose|The Order of the Day)\b"
    r"(?:(?!closure|allocation).)*?\bmotion for (?=(?:first|second|third) reading)"
    r"|(?:The )?(?:deferred vote|question having been put) on (?:the )?)",
    re.I,
)
LEAD_OUT = re.compile(
    r"[, ]+(?:(?:it|which (?:motion|question)) )?(?:was|is) (?:carried|lost|passed|defeated|negatived) o[nf] the following "
    r"division.*$|[, ]+having been (?:read|called),?$",
    re.I,
)
# A side whose names do not nearly add up to the printed count was not read right.
NAMES_TOLERANCE = 2


def _page_session(page):
    """'42-1', from the page's own address."""
    match = SESSION.search(page.xpath('string(//link[@rel="canonical"]/@href)'))
    if not match:
        raise ValueError("the page does not state its address")
    return f"{match[1]}-{match[2]}"


def _division_names(table):
    """Names in the table under an 'Ayes (74)' heading.

    From 2024 each cell holds an English and a hidden French copy of the name.
    """
    if table is None:
        return []
    cells = table.xpath('.//td//div[@lang="en"]') or table.xpath(".//td")
    return [name for name in (_text(cell) for cell in cells) if name]


def _english_blocks(element, skip):
    """The page's English text in order, as (kind, text or heading element)."""
    for child in element:
        if not isinstance(child.tag, str) or child.get("lang") == "fr" or child in skip:
            continue
        if child.tag == "h5" and "divisionHeader" in (child.get("class") or ""):
            yield "division", child
        elif child.tag in ("table", "tbody", "thead", "tr") or (
            child.tag in ("td", "div") and child.xpath(".//table|.//div|.//h5")
        ):
            yield from _english_blocks(child, skip)
        elif text := " ".join(" ".join(child.itertext()).split()).replace(" ,", ","):
            yield "text", text


def _subject(lines):
    """What was voted on, from the English lines printed before the result."""
    start = next((i for i in reversed(range(len(lines))) if SUBJECT_START.search(lines[i])), None)
    if start is None:
        return None
    # "Private Members' Notice of Motion No. 145:" or "Amendment to ..." stands
    # on the line above "Jess Dixon moved,".
    if (
        start
        and re.search(r"\bmoved\b", lines[start])
        and SUBJECT_START.search(lines[start - 1])
        and not re.search(r"\bmoved\b", lines[start - 1])
    ):
        start -= 1
    if LEAD_IN.match(lines[start]):
        subject = LEAD_OUT.sub("", LEAD_IN.sub("", lines[start]))
        return subject[0].upper() + subject[1:]
    kept = [
        line for line in lines[start:] if not PROCEDURE.search(line) and not re.match("Carried|Lost", line)
    ]
    return re.sub(r", which motion was (carried|lost) .*", "", " ".join(kept)) or None


def _marked_divisions(page, documents):
    """Divisions of a page since August 2022, where headings mark them.

    Each is {lines before it, yeas, nays, names: {ballot: printed names}}.
    """
    headers = page.xpath('//h5[contains(@class, "divisionHeader")]')
    counts = {h: int(first_match(r"(?<=\()\d+(?=\))", _text(h))) for h in headers}
    # The names are in the next table on the page, in all three page layouts.
    tables = {h: h.xpath("following::table[1]")[0] for h in headers if counts[h]}
    skip = set(tables.values())

    lines, found = [], []
    for kind, block in (b for document in documents for b in _english_blocks(document, skip)):
        if kind == "division" and "Ayes" in _text(block):
            found.append(
                {
                    "lines": lines,
                    "yeas": counts[block],
                    "nays": 0,
                    "names": {"yes": _division_names(tables.get(block)), "no": []},
                }
            )
            lines = []
        elif kind == "division":
            found[-1]["nays"] = counts[block]
            found[-1]["names"]["no"] = _division_names(tables.get(block))
        elif match := DIVISION_COUNTS.search(block):
            # Votes to adjourn are printed as totals only, without names.
            found.append(
                {"lines": [*lines, block], "yeas": int(match[1]), "nays": int(match[2]), "names": {}}
            )
            # The debate it interrupted goes on, and may end in a vote itself.
            lines = [line for line in lines if "moved adjournment" not in line]
        else:
            lines.append(block.removeprefix("The Bill passed. "))
    return found


def _plain_rows(page):
    """An older page's rows and paragraphs, in order, as lists of cells.

    A cell is the list of its paragraphs. Text rows hold English, then French.
    """
    for element in page.iter("tr", "p", "h1", "h2", "h3", "h4", "h5", "h6"):
        if element.tag == "tr":
            if element.xpath(".//table"):
                continue
            cells = [
                [_text(part) for part in cell.xpath(".//p|.//h1|.//h2|.//h3|.//h4|.//h5|.//h6") or [cell]]
                for cell in element.xpath("./td|./th")
            ]
        elif element.xpath("ancestor::tr[not(.//table)]"):
            continue  # already part of a row
        else:
            cells = [[_text(element)]]
        # A rule of underscores separates items, and once fills an empty place among the names.
        cells = [[text for text in cell if text.strip("_")] for cell in cells]
        if any(cells):
            yield cells


def _plain_divisions(page):
    """Divisions of a page before August 2022, in the form of _marked_divisions."""
    lines, found, side = [], [], None
    above = {}  # column -> (list of names, position) of the last name printed in it
    for cells in _plain_rows(page):
        # Until 2000 the riding that tells two members apart stands below the name.
        for column, cell in enumerate(cells):
            if column in above and len(cell) == 1 and re.fullmatch(r"\([^()]+\)", cell[0]):
                names, position = above.pop(column)
                names[position] += f" {cell[0]}"
                cell.clear()
        texts = [text for cell in cells for text in cell]
        if not texts:
            continue
        if totals := TOTALS.match(texts[0]):
            # A vote to adjourn. The debate it interrupted goes on, and may end in a vote itself.
            found.append({"lines": lines, "yeas": int(totals[1]), "nays": int(totals[2]), "names": {}})
            lines = [line for line in lines if not RESULT.search(line)]
            continue
        heading = SIDE.match(texts[0])
        printed_side = heading and ("yes" if heading[1].upper() == "AYES" else "no")
        if heading and (heading[3] or printed_side == side):
            continue  # repeated at the top of a printed page, as "AYES / POUR - Continued"
        if heading and heading[2]:
            side = printed_side
            above = {}
            if side == "yes":
                found.append(
                    {"lines": lines, "yeas": int(heading[2]), "nays": 0, "names": {"yes": [], "no": []}}
                )
                lines = []
            elif not found:
                side = None
                continue
            else:
                found[-1]["nays"] = int(heading[2])
            if not int(heading[2]):
                side = None
            continue
        if side:
            names = found[-1]["names"][side]
            if all(LAST_NAME.fullmatch(text) and (not text.isupper() or len(text) < 3) for text in texts):
                for column, cell in enumerate(cells):
                    names += cell
                    if cell:
                        above[column] = (names, len(names) - 1)
                if len(names) >= found[-1]["yeas" if side == "yes" else "nays"]:
                    side = None
                continue
            side = None
        above = {}
        if texts[0].isupper() and not re.search(r"\d", texts[0]):
            lines = []  # a heading: what stands above it is other business
        # The first cell is the English one; an empty one means the row is French only.
        lines = lines + cells[0]
    for division in found:
        # One page prints half the names twice and the other half not at all. MPPs who share a last
        # name are printed with their ridings, so a name that repeats is never a second person.
        division["names"] = {side: list(dict.fromkeys(names)) for side, names in division["names"].items()}
        printed = {"yes": division["yeas"], "no": division["nays"]}
        if any(abs(len(names) - printed[key]) > NAMES_TOLERANCE for key, names in division["names"].items()):
            division["names"] = {}
    return found


DIVISION_COLUMNS = {
    "session": str,
    "lines": pl.List(pl.String),
    "yeas": int,
    "nays": int,
    "names": pl.List(pl.Struct({"ballot": pl.String, "printed": pl.String})),
    "day": date,
    "number": int,
    "source_file": str,
}


def _printed_divisions(path):
    """Recorded votes of one sitting day as printed: names are not yet matched with members."""
    day = date.fromisoformat(path.name[:10])
    page = _html(path)
    session = _page_session(page)
    documents = page.xpath(
        '//div[contains(@class, "votesProceedingsDoc")'
        ' and not(ancestor::div[contains(@class, "votesProceedingsDoc")])]'
    )
    found = _marked_divisions(page, documents) if documents else _plain_divisions(page)
    for number, division in enumerate(found, 1):
        names = [
            {"ballot": ballot, "printed": name} for ballot, side in division["names"].items() for name in side
        ]
        yield {
            **division,
            "names": names,
            "session": session,
            "day": day,
            "number": number,
            "source_file": _relative(path),
        }


def _votes(divisions, members):
    """(vote, ballots) of each printed division."""
    for division in divisions:
        session, day = division["session"], division["day"]
        vote_id = f"{session}/{day}/{division['number']}"
        printed_result = [match[1] for line in division["lines"] if (match := RESULT.search(line))]
        subject = _subject(division["lines"])
        bill = re.search(r"\bBill (Pr\d+|\d+)\b", subject or "")
        vote = {
            "vote_id": vote_id,
            "session": session,
            "vote_date": day,
            "subject": subject,
            "bill_number": bill.group(1) if bill else None,
            # One vote (first reading of Bill 28 in 2022) is printed without a result.
            "result": OUTCOMES.get(printed_result[-1].lower(), "Lost")
            if printed_result
            else "Carried"
            if division["yeas"] > division["nays"]
            else "Lost",
            "yeas": division["yeas"],
            "nays": division["nays"],
            "source_file": division["source_file"],
        }
        ballots = []
        for entry in division["names"]:
            for name, member in members.identify_all(entry["printed"], day):
                known = member or {}
                ballots.append(
                    {
                        "vote_id": vote_id,
                        "person_name": known.get("person_name", name),
                        "party": known.get("party"),
                        "district": known.get("riding"),
                        "ballot": entry["ballot"],
                        "source_file": division["source_file"],
                    }
                )
        yield vote, ballots


def load_ola_votes(con):
    """Recorded votes in the Legislative Assembly of Ontario since September 1995.

    One saved Votes and Proceedings page per sitting day; most days have none.
    In the 36th Parliament's first session the names run together on the page, so
    those votes have totals and no ballots; votes to adjourn never list names.
    Voice votes are not recorded. Absent MPPs are not listed. Names are
    printed without party; name, riding and party come from the member pages,
    as they were on the day of the vote. A name that does not fit exactly one
    MPP is kept as printed, with no party.
    """
    files = raw_files("reports", "ola_votes", "*.html")
    if not files:
        print("note    legislatures.ola_votes: no sitting-day pages found, skipped")
        return
    members = _Members()
    pairs = list(_votes(parsed_dicts(files, _printed_divisions, DIVISION_COLUMNS), members))
    with _as_parquet([vote for vote, _ in pairs]) as table:
        replace_source(
            con,
            "core.votes",
            "legislatures.ola_votes",
            f"""
            SELECT 'ontario' AS level, 'Legislative Assembly of Ontario' AS body, * FROM {table}
        """,
        )
    with _as_parquet([ballot for _, ballots in pairs for ballot in ballots]) as table:
        replace_source(
            con, "core.vote_ballots", "legislatures.ola_votes", f"SELECT 'ontario' AS level, * FROM {table}"
        )


# --- Ontario MPP expenses -----------------------------------------------------

# Publisher's column -> core category.
MPP_COLUMNS = {
    "Travel ($)": "travel",
    "Accommodation ($)": "travel",
    "Meals ($)": "travel",
    "Hospitality / Events ($)": "hospitality",
}
# Tables on the two party-leader pages: heading -> role.
LEADER_TABLES = {
    "Leaders of the Official Opposition": "mpp",
    "Official Opposition Leaders' Staff": "staff",
    "Leaders of a Recognized Party": "mpp",
}


def _member_expense_lines():
    """Lines of every MPP's own expense file (a CSV per MPP)."""
    for path in raw_files("reports", "ola_member_expenses", "*.csv"):
        # adil-shamji--expenses-shamji-adil.csv: the name is only in the file name.
        slug = path.name.split("--")[0]
        with path.open(encoding="utf-8-sig", newline="") as handle:
            for record in csv.DictReader(handle):
                yield {
                    "slug": slug,
                    "person_name": None,
                    "role": "mpp",
                    "title": None,
                    "start": _iso_date(record["Date Incurred From"]),
                    "end": _iso_date(record["Date Incurred To"]),
                    "record": record,
                    "source_file": _relative(path),
                }


def _leader_expense_lines():
    """Expenses as party leader, which are not in the leader's own MPP file."""
    for path in raw_files("reports", "ola_member_expenses_annual", "*.html"):
        for table in _html(path).xpath("//table"):
            heading = _text(table.xpath("preceding::h2[1]")[0])
            header, *body = _table_rows(table)
            for record in (dict(zip(header, row, strict=True)) for row in body):
                yield {
                    "slug": None,
                    "person_name": _first_last(record["Name"]),
                    "role": LEADER_TABLES[heading],
                    "title": record.get("Title") or heading.replace("Leaders", "Leader"),
                    "start": _long_date(record["Date Incurred From"]),
                    "end": _long_date(record["Date Incurred To"]),
                    "record": record,
                    "source_file": _relative(path),
                }


def load_mpp_expenses(con):
    """MPPs' travel, accommodation, meal and hospitality claims.

    One row per claim line and non-zero amount column. The published lines are
    kept whole in raw.mpp_expense_lines.
    """
    lines = [*_member_expense_lines(), *_leader_expense_lines()]
    if not lines:
        print("note    legislatures.mpp_expenses: no expense files found, skipped")
        return
    members = _Members()
    raw_rows, core_rows = [], []
    for number, line in enumerate(lines, 1):
        record = line["record"]
        rows = members.by_slug.get(line["slug"]) or members.by_name.get(line["person_name"]) or []
        name = line["person_name"] or (
            rows[0]["person_name"] if rows else line["slug"].replace("-", " ").title()
        )
        # A few dates are missing ("EMPTY_DATE") or mistyped (2005, years before
        # this disclosure existed); use the claim's other date.
        start, end = ((d if d and d.year >= 2018 else None) for d in (line["start"], line["end"]))
        start, end = start or end, end or start
        raw_rows.append(
            {
                "line": number,
                "person_name": name,
                "role": line["role"],
                "title": line["title"],
                **record,
                "source_file": line["source_file"],
            }
        )
        # Party and riding on the day the claim ended. A few claims end shortly
        # after the MPP left office (travel home, cancelled events) and get the
        # last seat held. Staff have neither.
        member = (members.latest(rows, end) if line["role"] == "mpp" else None) or {}
        for column, category in MPP_COLUMNS.items():
            amount = _money(record[column])
            if amount:
                core_rows.append(
                    {
                        "person_name": name,
                        "role": line["role"],
                        "title": line["title"],
                        "district": member.get("riding"),
                        "party": member.get("party"),
                        "period_start": start,
                        "period_end": end,
                        "category": category,
                        "description": f"{column.removesuffix(' ($)')}: {record['Purpose of Expense'].strip()}"
                        f" ({record['Location'].strip()})",
                        "amount": amount,
                        "source_file": line["source_file"],
                    }
                )
    _save_raw(con, "mpp_expense_lines", raw_rows)
    with _as_parquet(core_rows) as table:
        replace_source(
            con,
            "core.expenses",
            "legislatures.mpp_expenses",
            f"""
            SELECT 'ontario' AS level, 'Legislative Assembly of Ontario' AS organization, * FROM {table}
        """,
        )


# --- Senate -------------------------------------------------------------------

# Publisher's column -> core category. "Living expenses" are a senator's
# lodging and meals while in Ottawa.
SENATE_COLUMNS = {
    "Office Expenses": "office",
    "Living Expenses": "travel",
    "Hospitality Expenses": "hospitality",
    "Travel Expenses": "travel",
}
# Heading of each summary table -> role of the people in it.
SENATE_GROUPS = {
    "Senators": "senator",
    "Senators Other": "senator",
    "Senate House Officers": "senator",
    "Administration": "official",
    "Senior Officers": "official",
}


def _senate_heading(page):
    """('Senators', first day, last day) from 'Senators from April 01, 2019 to June 30, 2019'."""
    text = _text(page.xpath('//div[@class="proactive-quarter-description"]')[0])
    label, start, end = full_match(r"(.+?) from (\w+ \d+, \d+) to (\w+ \d+, \d+)", text).groups()
    return label.strip(), _long_date(start), _long_date(end)


def load_senate_expenses(con):
    """Senators' quarterly expenses, one row per person, quarter and category.

    Amounts are for the quarter alone, not cumulative. A senator who holds a
    House office is shown with '*' for office and hospitality in the senators'
    table; those amounts are in the House officers' table, so the two add up.
    Contracts awarded are listed without amounts and are not in these totals.
    """
    rows, seen = [], set()
    for path in raw_files("senate_expenses", "summary", "*.html"):
        page = _html(path)
        group, start, end = _senate_heading(page)
        # When a group had no page of its own the site returned the senators'
        # table again, so each heading is read once per quarter.
        tables = page.xpath("//table")
        if not tables or (group, start) in seen:
            continue
        seen.add((group, start))
        header, *body = _table_rows(tables[0])
        for record in (dict(zip(header, row, strict=True)) for row in body):
            for column, category in SENATE_COLUMNS.items():
                amount = _money(record.get(column))
                if amount is None:
                    continue
                rows.append(
                    {
                        "person_name": _first_last(record["Name"].removesuffix("*").strip()),
                        "role": SENATE_GROUPS[group],
                        "title": record.get("Title") or "Senator",
                        "district": record.get("Province (designation)"),
                        "party": record.get("Affiliation"),
                        "period_start": start,
                        "period_end": end,
                        "category": category,
                        "description": column if group != "Senators Other" else f"{column} (Senators Other)",
                        "amount": amount,
                        "source_file": _relative(path),
                    }
                )
    if not rows:
        print("note    legislatures.senate_expenses: no summary pages found, skipped")
        return
    with _as_parquet(rows) as table:
        replace_source(
            con,
            "core.expenses",
            "legislatures.senate_expenses",
            f"""
            SELECT 'federal' AS level, 'Senate of Canada' AS organization, * FROM {table}
        """,
        )


DETAIL_FILE = re.compile(r"(\d{4}-Q\d)-(Contract|Hospitality|Travel)-(\w+)-(\d+)\.html")
# Published column -> raw table column, over the three kinds of page.
DETAIL_COLUMNS = {
    "Traveller": "traveller",
    "Start Date": "start_date",
    "End Date": "end_date",
    "Itinerary": "itinerary",
    "Purpose": "purpose",
    "Air Bus Train": "transport_air_bus_train",
    "Other Ground Transp.": "transport_other",
    "Per Diems": "per_diems",
    "Accom.": "accommodation",
    "Other": "other_costs",
    "Total Amount (before tax)": "amount",
    "Amount (before tax)": "amount",
    "Date": "start_date",
    "Municipality": "municipality",
    "Provider": "provider",
    "Internal Guest": "internal_guests",
    "External Guest": "external_guests",
    "Subject": "purpose",
    "Contract Period": "contract_period",
    "Original Contract Value": "original_contract_value",
    "Current Contract Value": "current_contract_value",
    "Comment": "comment",
    # Until March 2020, trips are dated by week and hospitality by month.
    "Start Week of": "start_date",
    "End Week of": "end_date",
    "Date (Month of)": "start_date",
    "Amendment(s) in Previous Quarters": "amended_before",
    "Amendment(s) in Current Quarter": "amended_in_quarter",
    "Total Amended Contract Value": "current_contract_value",
}
DATE_PRECISION = {"Start Week of": "week", "Date (Month of)": "month"}  # else day
DETAIL_MONEY = {
    "transport_air_bus_train",
    "transport_other",
    "per_diems",
    "accommodation",
    "other_costs",
    "amount",
    "original_contract_value",
    "current_contract_value",
    "amended_before",
    "amended_in_quarter",
}


SENATE_DETAIL_COLUMNS = {
    **dict.fromkeys(
        (
            "quarter",
            "kind",
            "person_group",
            "person_id",
            "person_name",
            "affiliation_or_title",
            "province",
        ),
        str,
    ),
    **{name: float if name in DETAIL_MONEY else str for name in DETAIL_COLUMNS.values()},
    "date_precision": str,
    "source_file": str,
}


def _senate_detail_rows(path):
    """The lines of one person's travel, hospitality or contracts in a quarter."""
    quarter, kind, group, person_id = full_match(DETAIL_FILE, path.name).groups()
    page = _html(path)
    profile = page.xpath('//div[contains(@class, "proactive-profile")]')[0]
    subtitles = [_text(p) for p in profile.xpath('.//p[contains(@class, "subtitle")]')]
    header, *body = _table_rows(page.xpath("//table")[0])
    precision = next(
        (DATE_PRECISION[column] for column in header if column in DATE_PRECISION),
        None if kind == "Contract" else "day",
    )
    traveller = None
    for cells in body:
        if len(cells) != len(header):  # "Sub-total", "Grand Total"
            continue
        row = dict.fromkeys(DETAIL_COLUMNS.values())
        for column, value in zip(header, cells, strict=True):
            name = DETAIL_COLUMNS[column]
            row[name] = _money(value) if name in DETAIL_MONEY else value or None
        # The traveller is printed on the first of their trips only.
        traveller = row["traveller"] = row["traveller"] or traveller
        yield {
            "quarter": quarter,
            "kind": kind.lower(),
            "person_group": group,
            "person_id": person_id,
            "person_name": _first_last(_text(profile.xpath(".//h2")[0])),
            "affiliation_or_title": subtitles[0] if subtitles else None,
            "province": subtitles[1] if len(subtitles) > 1 else None,
            **row,
            "date_precision": precision,
            "source_file": _relative(path),
        }


def load_senate_expense_details(con):
    """Line items behind the Senate summary (April 2019 onward), in raw only.

    The same money is already in core.expenses as quarterly totals. Contract
    lines give contract values, not amounts paid in the quarter. date_precision
    says whether start_date is a day, the week starting then, or a month.
    """
    files = raw_files("senate_expenses", "details", "*.html")
    if not files:
        print("note    legislatures.senate_expense_details: no detail pages found, skipped")
        return
    con.execute(f"""
        CREATE OR REPLACE TABLE raw.senate_expense_details AS
        SELECT * FROM {parsed_rows(files, _senate_detail_rows, SENATE_DETAIL_COLUMNS)}
    """)


def load_senate_contracts(con):
    """Contracts awarded by the Senate Administration each quarter, in raw only.

    A contract is listed again in each quarter it is amended, so values must
    not be added up across quarters.
    """
    rows = []
    for path in raw_files("senate_expenses", "contracts", "*.html"):
        page = _html(path)
        _, start, end = _senate_heading(page)
        for table in page.xpath("//table"):
            header, *body = _table_rows(table)
            for record in (dict(zip(header, row, strict=True)) for row in body if len(row) == len(header)):
                rows.append(
                    {
                        "period_start": start,
                        "period_end": end,
                        "subject": record["Subject"],
                        "vendor": record["Provider"],
                        "contract_period": record["Contract Period"],
                        "original_value": _money(record["Original Contract Value"]),
                        # The column was renamed when the comment column was added.
                        "current_value": _money(
                            record.get("Current Contract Value") or record.get("Total Amended Contract Value")
                        ),
                        "comment": record.get("Comment"),
                        "source_file": _relative(path),
                    }
                )
    if not rows:
        print("note    legislatures.senate_contracts: no contract pages found, skipped")
        return
    _save_raw(con, "senate_contracts", rows)


# --- Pay ----------------------------------------------------------------------

# Entries that are not a yearly amount: a rate per mile or trip, or a deduction
# per day of absence.
NOT_ANNUAL = {
    "Deduction",
    "Mileage",
    "Travel Expense",
    "Moving or Transportation Expenses",
    "Transportation, Travelling and Telecommunication",
}
# Offices that are filled from either chamber, or from neither.
NO_CHAMBER = {
    "Prime Minister",
    "Minister",
    "Minister of State",
    "Secretary of State",
    "Governor General of Canada",
}
# The file does not say which chamber these belong to. Their recent rates follow
# the Senate's scale, not the House's (2026: chair $14,600, House $14,700).
CHAMBER_NOT_STATED = {"Chair of Committee", "Vice-Chair of Standing Committee", "Government Whip"}


def _pay_chamber(role, ordinal):
    """The file names no chamber. Its own ordering puts the Senate's offices at
    338-390 (some, such as 'Opposition Whip (1)', do not say Senate)."""
    if role in NO_CHAMBER | CHAMBER_NOT_STATED or "National Security and Intelligence" in role:
        return None
    return "Senate" if 338 <= ordinal <= 390 else "House of Commons"


def load_politician_pay_history(con):
    """Federal pay rates since 1867 (Library of Parliament), one row per rate.

    kind is 'base' for the allowance every MP or senator gets and 'additional'
    for everything paid on top of it (the Governor General's salary, also in
    the file, is 'base'). annual_amount is NULL for entries that
    are not a yearly amount; the published number is always in amount.
    """
    files = raw_files("reports", "mp_salaries", "*.xml")
    if not files:
        print("note    legislatures.politician_pay_history: file not found, skipped")
        return
    rows, seen = [], set()
    for path in files:
        for element in ET.parse(path).getroot():
            record = {child.tag: (child.text or "").strip() or None for child in element}
            role, pay_type = record["RoleNameEn"], record["SalaryTypeEn"]
            note = re.sub(r"<[^>]+>", "", record.get("RoleSalaryNotesEn") or "").strip() or None
            amount = float(_required(record, "Amount"))
            # Early members were paid per day in a short session, a yearly sum
            # in a longer one ("- 30 days" / "+ 30 days").
            per_day = record.get("PeriodicLongEn") == "per diem" or re.match(r"- ?\d+ days", note or "", re.I)
            annual = pay_type not in NOT_ANNUAL and not per_day and amount > 0
            row = {
                "role": role,
                "effective_date": date.fromisoformat(_required(record, "StartDate")[:10]),
                "end_date": date.fromisoformat(record["EndDate"][:10]) if record["EndDate"] else None,
                "annual_amount": amount if annual else None,
                "amount": amount,
                "pay_type": pay_type,
                "kind": "base"
                if pay_type == "Basic Sessional Indemnity"
                or (role == "Governor General of Canada" and pay_type == "Salary")
                else "additional",
                "chamber": _pay_chamber(role, int(_required(record, "RoleOrdinal"))),
                "note": note,
                "source_file": _relative(path),
            }
            # One office is listed twice with identical rates.
            if (key := (role, row["effective_date"], pay_type, amount, row["annual_amount"])) not in seen:
                seen.add(key)
                rows.append(row)
    _save_raw(con, "politician_pay_history", rows)


# Sections that set pay: act file -> (sections, what the percentage is of).
PAY_SECTIONS = {
    "legislative-assembly-act.html": ("Legislative Assembly Act", {"61", "62"}),
    "executive-council-act.html": ("Executive Council Act", {"3"}),
}
PERCENT = re.compile(r"(\d+(?:\.\d+)?) per cent")
POSITION = re.compile(
    r"^\d+(?:\.\d+)?\. (?P<listed>.+?), [\d.]+ per cent"  # s. 62: "1. Speaker, 31.2 per cent."
    r"|annual salary of every (?P<every>.+?) is "  # Executive Council Act
    r"|^\(\d+\) The (?P<named>.+?) shall receive"  # the Premier
    r"|^61 \(1\) Every (?P<member>member of the Assembly) shall"
)


def load_ontario_pay_rules(con):
    """MPP and minister pay as the two Ontario Acts state it: percentages only.

    One row per clause that sets a percentage, with its exact text. No dollar
    amounts are worked out, because the Acts state none.
    """
    rows = []
    for path in raw_files("reports", "mpp_salary_statute", "*.html"):
        act, sections = PAY_SECTIONS[path.name]
        section = subsection = None
        for paragraph in _html(path).xpath(
            '//p[@class="section" or @class="subsection" or @class="paragraph"]'
        ):
            clause = _text(paragraph)
            if paragraph.get("class") == "section" and (
                match := re.match(r"(\d+(?:\.\d+)?) (?:\(([\d.]+)\))?", clause)
            ):
                section, subsection = match.groups()
            elif paragraph.get("class") == "subsection" and (match := re.match(r"\(([\d.]+)\)", clause)):
                subsection = match.group(1)
            percent, position = PERCENT.search(clause), POSITION.search(clause)
            if section not in sections or not percent or not position:
                continue
            item = re.match(r"([\d.]+)\. ", clause) if paragraph.get("class") == "paragraph" else None
            reference = (
                f"s. {section}"
                + (f" ({subsection})" if subsection else "")
                + (f", para. {item[1]}" if item else "")
            )
            base = section == "61"
            rows.append(
                {
                    "act": act,
                    "section": reference,
                    "position": next(filter(None, position.groupdict().values())),
                    "kind": "base" if base else "additional",
                    "percent": float(percent.group(1)),
                    "percent_of": "annual sessional allowance of a member of the House of Commons"
                    if base
                    else "annual salary of a member of the Assembly",
                    "clause_text": clause,
                    "source_file": _relative(path),
                }
            )
    if not rows:
        print("note    legislatures.ontario_pay_rules: Acts not found, skipped")
        return
    _save_raw(con, "ontario_pay_rules", rows)


# --- City of Toronto Financial Information Return -----------------------------


def _toronto_fir_lines(path):
    """Toronto's records from a year's file, which covers every municipality.

    The files unpack to about 150 MB each, so lines are filtered as they are
    read. 1999 is Toronto's assessment code.
    """
    year = first_match(r"\d{4}(?=\.zip$)", path.name)
    with zipfile.ZipFile(path) as archive, archive.open(archive.namelist()[0]) as handle:
        header = handle.readline()
        prefix = f'{year},"1999",'.encode()
        wanted = b"".join([header, *(line for line in handle if line.startswith(prefix))])
    for record in csv.DictReader(io.StringIO(wanted.decode("utf-8-sig", errors="replace"))):
        yield {key.lower(): (value or "").strip() or None for key, value in record.items()} | {
            "source_file": _relative(path)
        }


def load_fir_toronto(con):
    """City of Toronto actual expenses and revenue by function, 2009 onward.

    Source: the province's Financial Information Return. Schedule 40 is the
    consolidated statement of operations (expenses by function and type of
    cost), Schedule 10 the revenue. "Consolidated" includes the city's
    agencies: police, TTC, library, public health, community housing.

    Expenses are the amounts before the adjustments that move overhead between
    functions (they add to zero). Every schedule of Toronto's return since
    2000 is kept in raw.fir_toronto. Years before 2009 are left out of core:
    until then the return counted debt repayment and transfers to reserves as
    spending and left out amortization, so the totals are not comparable.
    """
    records = [
        r
        for path in raw_files("page_links", "ontario_fir", "fir_data_*.zip")
        for r in _toronto_fir_lines(path)
    ]
    if not records:
        print("note    legislatures.fir_toronto: no yearly files found, skipped")
        return
    _save_raw(con, "fir_toronto", records)

    # slc is schedule.line.column, e.g. slc.40X.L0420.C01.03
    con.execute("""
        CREATE OR REPLACE TEMP VIEW fir_lines AS
        SELECT marsyear::INT AS year, regexp_extract(slc, '^slc\\.(\\w+)\\.', 1) AS schedule,
               regexp_extract(slc, '\\.L(\\w+)\\.', 1) AS line,
               regexp_extract(slc, '\\.C01\\.(\\w+)$', 1) AS col,
               trim(schedule_line_desc) AS label, trim(schedule_column_desc) AS column_label,
               amount::DOUBLE AS amount, value_text, source_file
        FROM raw.fir_toronto
        WHERE marsyear::INT >= 2009 AND regexp_matches(slc, '^slc\\.(10|40)X\\.')
    """)
    replace_source(
        con,
        "core.spending",
        "legislatures.fir_toronto",
        """
        WITH groups AS (  -- line 0499 is the subtotal, and the name, of lines 04xx
            SELECT year, left(line, 2) AS prefix, label AS group_name
            FROM fir_lines WHERE schedule = '40X' AND line LIKE '__99' AND line <> '9999' AND label IS NOT NULL
            GROUP BY ALL
        ),
        expenses AS (
            SELECT l.year, 'actual' AS measure, l.amount, l.source_file,
                   -- Line 1910 is outside every group and named only 'Other'.
                   coalesce(group_name, 'Other') AS program,
                   CASE WHEN l.label = 'Other' AND group_name IS NOT NULL
                        THEN group_name || ' - Other' ELSE l.label END AS organization,
                   column_label AS category
            FROM fir_lines AS l
            LEFT JOIN groups AS g ON g.year = l.year AND g.prefix = left(l.line, 2)
            WHERE schedule = '40X' AND line NOT LIKE '__99' AND line <> '9910'
              -- Types of cost: salaries, interest, materials, contracted
              -- services, rents, external transfers, amortization. The other
              -- columns are totals (07, 11) and internal adjustments (12, 13).
              AND col IN ('01', '02', '03', '04', '05', '06', '16')
        ),
        revenue AS (
            SELECT year, 'revenue' AS measure, amount, source_file,
                   CASE WHEN line < '0600' THEN 'Property taxation'
                        WHEN line < '0800' THEN 'Unconditional grants'
                        WHEN line < '0900' THEN 'Conditional grants'
                        WHEN line < '1100' THEN 'Revenue from other municipalities'
                        WHEN line < '1300' THEN 'User fees and service charges'
                        WHEN line < '1500' THEN 'Licences, permits, rents, etc.'
                        WHEN line < '1700' THEN 'Fines and penalties'
                        ELSE 'Other revenue' END AS program,
                   -- Drop form references such as "(SLC 12 9910 01)"; name the
                   -- free-text "Other" lines by what the city wrote in.
                   CASE WHEN label = 'Other' THEN 'Other - ' || coalesce(
                            (SELECT min(trim(t.value_text)) FROM fir_lines AS t
                             WHERE t.schedule = '10X' AND t.year = r.year AND t.line = r.line AND t.col = '0A'),
                            'not specified')
                        ELSE trim(regexp_replace(label, '\\s*(\\(SL(C .*)?|For UT.*)$', '')) END AS organization,
                   NULL AS category
            FROM fir_lines AS r
            -- 0299, 0499, 1099 and 1299 are single lines despite the 99 ending;
            -- the rest of the 99s are subtotals. Lines from 1906 on are the
            -- surplus calculation and memo items.
            WHERE schedule = '10X' AND col = '01' AND line < '1906'
              AND (line NOT LIKE '__99' OR line IN ('0299', '0499', '1099', '1299'))
        )
        SELECT 'toronto' AS level, year::VARCHAR AS fiscal_year, make_date(year, 1, 1) AS period_start,
               make_date(year, 12, 31) AS period_end, 'year' AS grain, * EXCLUDE (year)
        FROM (SELECT * FROM expenses UNION ALL BY NAME SELECT * FROM revenue)
        WHERE amount <> 0
    """,
    )


LOADERS = {
    "ola_members": load_ola_members,
    "ola_bills": load_ola_bills,
    "ola_votes": load_ola_votes,
    "mpp_expenses": load_mpp_expenses,
    "senate_expenses": load_senate_expenses,
    "senate_expense_details": load_senate_expense_details,
    "senate_contracts": load_senate_contracts,
    "politician_pay_history": load_politician_pay_history,
    "ontario_pay_rules": load_ontario_pay_rules,
    "fir_toronto": load_fir_toronto,
}
