"""Who held office, and which public money each office-holder answered for or voted on.

Reference tables that let a year of spending be set beside its government, minister,
members and money bills. They hold no spending themselves.

Everything that is a judgement (which names are one organization, which minister answers
for which department, how a riding is spelled) is a row in ingest/seeds/, not code.

Dates are inclusive at both ends. An open end means still in office.
"""

import re
import unicodedata
import xml.etree.ElementTree as ET
from collections import defaultdict
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from functools import cache, wraps
from pathlib import Path
from tempfile import TemporaryDirectory

import polars as pl

from ingest.common import inputs_read, raw_files, sql_path
from ingest.legislatures import _html, _member_rows, _text

SEEDS = Path(__file__).with_name("seeds")
EARLIEST = date(2006, 1, 1)  # the first year of any government shown on the site
PARLINFO = "https://lop.parl.ca/en/parlinfo"
OLA = "https://www.ola.org/en/members"
# Keys of export/sources.py.
LIBRARY, ASSEMBLY, CITY = (
    "accountability.parlinfo",
    "accountability.ola_members",
    "accountability.toronto_mayors",
)

TABLES = """
-- An organization keeps its id when it is renamed.
CREATE TABLE IF NOT EXISTS core.organizations (
    level VARCHAR NOT NULL, organization_id VARCHAR NOT NULL, name VARCHAR NOT NULL,
    kind VARCHAR);                   -- institutional form (federal only)
-- Every spelling found in spending, contracts, grants, payments and projects. Join on
-- (level, published_name). No id means it matches no organization in the spending figures.
CREATE TABLE IF NOT EXISTS core.organization_names (
    level VARCHAR NOT NULL, published_name VARCHAR NOT NULL, name_key VARCHAR NOT NULL,
    organization_id VARCHAR,
    relation VARCHAR NOT NULL,       -- same | renamed | part | unmatched
    note VARCHAR);
-- What each federal program spent its money on. The same dollars as federal.infobase_program.
CREATE TABLE IF NOT EXISTS core.program_objects (
    level VARCHAR NOT NULL, fiscal_year VARCHAR NOT NULL, period_start DATE NOT NULL,
    organization VARCHAR NOT NULL, program VARCHAR NOT NULL, category VARCHAR NOT NULL,
    amount DECIMAL(18, 2));
-- What yearly comparisons need to know: mergers and splits, and years that do not compare.
CREATE TABLE IF NOT EXISTS core.organization_events (
    level VARCHAR NOT NULL, organization_id VARCHAR NOT NULL,
    kind VARCHAR NOT NULL,           -- formed_from | not_comparable
    fiscal_year VARCHAR,             -- first year of the new basis, for not_comparable
    other_organization_id VARCHAR,   -- the predecessor, for formed_from
    note VARCHAR);
CREATE TABLE IF NOT EXISTS core.governments (
    level VARCHAR NOT NULL, start_date DATE NOT NULL, end_date DATE,
    leader VARCHAR, leader_title VARCHAR NOT NULL, party VARCHAR,
    term VARCHAR,                    -- Parliament number or council term
    is_majority BOOLEAN,             -- NULL where parties do not sit (Toronto)
    note VARCHAR, source_url VARCHAR);
CREATE TABLE IF NOT EXISTS core.ministers (
    level VARCHAR NOT NULL, person_name VARCHAR NOT NULL, party VARCHAR, role VARCHAR NOT NULL,
    title VARCHAR, minister_organization VARCHAR, portfolio VARCHAR, is_acting BOOLEAN,
    start_date DATE NOT NULL, end_date DATE, source_url VARCHAR);
-- The ministers who answered for an organization, with the part of their time that counts.
CREATE TABLE IF NOT EXISTS core.organization_ministers (
    level VARCHAR NOT NULL, organization_id VARCHAR NOT NULL, person_name VARCHAR NOT NULL,
    party VARCHAR, title VARCHAR,
    link VARCHAR NOT NULL,           -- department | portfolio (the organization reports through)
    start_date DATE NOT NULL, end_date DATE);
CREATE TABLE IF NOT EXISTS core.member_terms (
    level VARCHAR NOT NULL, person_id VARCHAR NOT NULL, person_name VARCHAR NOT NULL, party VARCHAR,
    district VARCHAR, district_key VARCHAR, province VARCHAR, term VARCHAR,
    start_date DATE NOT NULL, end_date DATE,
    date_basis VARCHAR NOT NULL);    -- person | council term
-- Every riding name in the federal grants. No district_key means it names no riding held
-- since 2015: an older riding, a city, "Not Coded".
CREATE TABLE IF NOT EXISTS core.riding_names (
    published_name VARCHAR NOT NULL, district_key VARCHAR,
    basis VARCHAR NOT NULL);         -- same | renamed, from ballots | spelling | unmatched
-- Budget lines that are not programs, so a signal about them would mean nothing.
CREATE TABLE IF NOT EXISTS core.signal_exclusions (
    level VARCHAR NOT NULL, organization VARCHAR, program VARCHAR, reason VARCHAR NOT NULL);
CREATE TABLE IF NOT EXISTS core.money_items (
    level VARCHAR NOT NULL, item_id VARCHAR NOT NULL, session VARCHAR, number VARCHAR, title VARCHAR,
    kind VARCHAR NOT NULL,           -- see KINDS
    fiscal_year VARCHAR, fiscal_year_basis VARCHAR, status VARCHAR,
    introduced_date DATE, latest_date DATE);
CREATE TABLE IF NOT EXISTS core.money_votes (
    level VARCHAR NOT NULL, vote_id VARCHAR NOT NULL, item_id VARCHAR NOT NULL,
    stage VARCHAR NOT NULL,
    decides BOOLEAN NOT NULL);       -- a yes is a vote for the measure itself
"""

# --- Helpers ------------------------------------------------------------------


@contextmanager
def _as_parquet(rows):
    with TemporaryDirectory() as folder:
        path = Path(folder) / "rows.parquet"
        pl.DataFrame(rows, infer_schema_length=None).write_parquet(path)
        yield f"read_parquet({sql_path(path)})"


def _replace(con, table, rows, level=None, source=None):
    """Replace a table's rows (for one level), stored sorted.

    ``source`` is a key of export/sources.py. Tables worked out from other tables or seeds
    have none, so they do not appear among the site's sources.
    """
    con.execute("BEGIN")
    try:
        con.execute(f"DELETE FROM {table}" + (f" WHERE level = '{level}'" if level else ""))
        if rows:
            with _as_parquet(rows) as parquet:
                con.execute(f"INSERT INTO {table} BY NAME SELECT DISTINCT * FROM {parquet} ORDER BY ALL")
        if source:
            con.execute(
                "INSERT INTO core.load_log (source, core_table, row_count) VALUES (?, ?, ?)",
                [source, table, len(rows)],
            )
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise


def _always_runs(load):
    """These loaders also read seeds and other loaders' tables, which the runner cannot watch.

    With no inputs recorded it runs them every time; all five take about 20 seconds.
    """

    @wraps(load)
    def run(con):
        con.execute(TABLES)
        load(con)
        inputs_read.clear()

    return run


def _seed(name):
    """A seed file as dicts. Blank cells are None."""
    frame = pl.read_csv(SEEDS / f"{name}.csv", infer_schema=False)
    return frame.to_dicts()


def _rows(con, query, params=None):
    cursor = con.execute(query, params)
    columns = [column[0] for column in cursor.description]
    return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]


def _plain(text):
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()


def name_key(name):
    """What two spellings of one organization share.

    'Ministry Of The Attorney General' and 'Attorney General' -> 'attorney general';
    'Department of Health', 'Health Department' and 'HEALTH' -> 'health';
    'Office of the Premier' and 'Premier, Office of the' -> 'premier office of'.
    """
    # Apostrophes are published as ', a curly quote, "?" or not at all.
    text = re.sub(r"['\u2019?]", "", name).replace("&", " and ")
    text = " ".join(re.sub(r"[^a-z0-9]", " ", _plain(text)).split())
    text = " ".join(re.sub(r"\bthe\b", " ", text).split())
    text = re.sub(r"\b(ministry|department)\b( of\b| for\b)?", " ", text)
    text = " ".join(text.split())
    return re.sub(r"^office of (.+)$", r"\1 office of", text)


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", _plain(name).replace("'", "").replace("&", "and")).strip("-")


def riding_key(name):
    """'(05) Winnipeg Centre', 'Winnipeg Centre (Manitoba)' and 'WINNIPEG-CENTRE' share a key.

    The bracketed parts are a province number, a province or the year of the riding map.
    Dashes, accents and apostrophes are written in many ways.
    """
    return re.sub(r"[^a-z0-9]", "", _plain(re.sub(r"\([^)]*\)", " ", name)))


def _day(text):
    """'2025-03-14T04:00:00Z' -> date. Midnight in Ottawa, so the date part is right."""
    return date.fromisoformat(text[:10]) if text else None


def overlap(*periods):
    """The days common to all (start, end) periods, or None. An end of None is open."""
    start = max(period[0] for period in periods)
    end = min((period[1] for period in periods if period[1]), default=None)
    return None if end and end < start else (start, end)


# --- Organizations ------------------------------------------------------------


@_always_runs
def load_organizations(con):
    """One id per organization, whatever it was called.

    Federal ids are GC InfoBase's own. Ontario and Toronto ids are made from the newest name.
    Contracts, grants and payments use other spellings than the spending sources; those
    that match no spending organization are given no id, so they are never guessed at.
    """
    organizations, names, events = [], {}, []
    ids = {}  # (level, name key) -> id

    def add_name(level, published, organization_id, relation="same", note=None):
        ids.setdefault((level, name_key(published)), organization_id)
        names.setdefault(
            (level, name_key(published)),
            {
                "level": level,
                "name_key": name_key(published),
                "organization_id": organization_id,
                "published_name": published,
                "relation": relation,
                "note": note,
            },
        )

    for row in _infobase_organizations(con):
        organizations.append({key: row[key] for key in ("level", "organization_id", "name", "kind")})
        add_name("federal", row["name"], row["organization_id"])
        for other in row["other_names"]:
            add_name("federal", other, row["organization_id"], "renamed")

    seed = _seed("organizations")
    published = _rows(
        con,
        """SELECT level, organization AS name, max(period_start) AS newest FROM core.spending
           WHERE organization IS NOT NULL AND source IN
               ('ontario.ministry_statements', 'ontario.fao_spending', 'toronto.operating_budget')
           GROUP BY ALL ORDER BY newest DESC, min(source) DESC, name""",
    )
    renamed = {
        (row["level"], name_key(row["published_name"])): row
        for row in seed
        if row["relation"] in ("same", "renamed", "part")
    }
    seen = set()
    for row in published:
        # The newest name comes first and names the organization, unless the seed says otherwise.
        rename = renamed.get((row["level"], name_key(row["name"])))
        display = rename["organization"] if rename else tidy_name(row["level"], row["name"])
        organization_id = slug(display)
        if (row["level"], organization_id) not in seen:
            seen.add((row["level"], organization_id))
            organizations.append(
                {"level": row["level"], "organization_id": organization_id, "name": display, "kind": None}
            )
        add_name(
            row["level"],
            row["name"],
            organization_id,
            rename["relation"] if rename else "same",
            rename["note"] if rename else None,
        )
    for row in seed:
        target = ids.get((row["level"], name_key(row["organization"])))
        if row["level"] != "federal" and (row["level"], slug(row["organization"])) in seen:
            target = slug(row["organization"])
        if target is None:
            continue  # its spending is not loaded
        if row["relation"] == "formed_from":
            other = ids.get((row["level"], name_key(row["published_name"])))
            if other:
                events.append(
                    {
                        "level": row["level"],
                        "organization_id": target,
                        "kind": "formed_from",
                        "fiscal_year": None,
                        "other_organization_id": other,
                        "note": row["note"],
                    }
                )
            continue
        add_name(row["level"], row["published_name"], target, row["relation"], row["note"])
        if row["break_from"]:
            events.append(
                {
                    "level": row["level"],
                    "organization_id": target,
                    "kind": "not_comparable",
                    "fiscal_year": row["break_from"],
                    "other_organization_id": None,
                    "note": row["note"],
                }
            )
    _replace(con, "core.organizations", organizations)
    _replace(con, "core.organization_names", _published_names(con, names))
    _replace(con, "core.organization_events", events)
    _replace(con, "core.signal_exclusions", _seed("signal_exclusions"))


def _published_names(con, names):
    """Each spelling in the loaded data, with the organization its key belongs to."""
    # Toronto's yearly return lists services, not divisions; StatCan's data has no organizations.
    found = _rows(
        con,
        """SELECT DISTINCT level, organization AS published_name FROM (
               SELECT level, organization FROM core.spending
               WHERE source <> 'legislatures.fir_toronto' AND source NOT LIKE 'reference.%'
               UNION ALL SELECT level, organization FROM core.contracts
               UNION ALL SELECT level, organization FROM core.grants
               UNION ALL SELECT level, organization FROM core.payments
               UNION ALL SELECT level, organization FROM core.infrastructure_projects
               -- MPs', senators' and councillors' expenses name offices, not departments.
               UNION ALL SELECT level, organization FROM core.expenses
               WHERE source = 'disclosures.ontario_expenses'
               UNION ALL SELECT level, target FROM core.lobbying_targets WHERE target_type = 'ministry')
           WHERE organization IS NOT NULL ORDER BY ALL""",
    )
    unmatched = {"organization_id": None, "relation": "unmatched", "note": None}
    result = []
    for row in found:
        key = name_key(row["published_name"])
        match = names.get((row["level"], key), unmatched)
        result.append({**row, "name_key": key} | {k: match[k] for k in unmatched})
    return result


def tidy_name(level, name):
    """'Ministry Of Northern Development And Mines' -> 'Northern Development and Mines'."""
    if level != "ontario":
        return name
    name = re.sub(r"^Ministry (of |for )(the )?", "", name, flags=re.I)
    name = re.sub(r"\b(Of|And|The)\b", lambda word: word[0].lower(), name)
    # Index style: "Premier, Office of the".
    return re.sub(r"^(.+), Office of the$", r"Office of the \1", name)


CSV = "header = true, quote = '\"', escape = '\"', all_varchar = true, max_line_size = 20000000"


def _infobase_tables(con):
    """SQL for InfoBase's organization and code lists, or None if not downloaded."""
    files = {path.name: path for path in raw_files("canada_open_data", "gc_infobase", "*.csv")}
    if not {"organizations.csv", "reference_values.csv"} <= set(files):
        print("note    accountability: no GC InfoBase organization list, skipped")
        return None
    return tuple(
        f"read_csv({sql_path(files[name])}, {CSV})" for name in ("organizations.csv", "reference_values.csv")
    )


def _infobase_organizations(con):
    """InfoBase organizations that have spending, with every name they had since 2006."""
    tables = _infobase_tables(con)
    if (
        not tables
        or not con.execute(
            "SELECT 1 FROM duckdb_tables() WHERE schema_name = 'raw' AND table_name = 'infobase_votes'"
        ).fetchone()
    ):
        return []
    return _rows(
        con,
        f"""
        WITH spending AS (
            SELECT org_id::VARCHAR AS id, trim(max(org_name)) AS name FROM raw.infobase_votes GROUP BY 1
        ), listed AS (
            SELECT o.id, list_sort(list_distinct(flatten(list([o.legal_title_en, o.applied_title_en])))) AS titles,
                arg_max(f.name_en, o.year) AS kind
            FROM {tables[0]} o LEFT JOIN {tables[1]} f
                ON f.type = 'institutional_form' AND f.id = o.insitutional_form_id
            WHERE o.year::INTEGER >= {EARLIEST.year} GROUP BY o.id
        )
        SELECT 'federal' AS level, s.id AS organization_id, s.name, l.kind,
            list_filter(coalesce(l.titles, []), lambda t: t IS NOT NULL AND t <> s.name) AS other_names
        FROM spending s LEFT JOIN listed l USING (id) ORDER BY s.id
        """,
    )


def load_program_objects(con):
    """GC InfoBase: spending by program and standard object, voted and statutory together.

    Complete from 2015-16. Earlier years lack part of the statutory spending, so a department's
    parts would not add up to its program totals, and they are left out.
    """
    con.execute(TABLES)
    files = {path.name: path for path in raw_files("canada_open_data", "gc_infobase", "*.csv")}
    needed = ("programs_voted_spending.csv", "programs_statutory_spending.csv", "reference_values.csv")
    if not set(needed) <= set(files):
        print("note    accountability: no spending by program and object, skipped")
        return
    voted, statutory, codes = (f"read_csv({sql_path(files[name])}, {CSV})" for name in needed)
    con.execute("DELETE FROM core.program_objects")
    con.execute(f"""
        INSERT INTO core.program_objects BY NAME
        WITH names AS (SELECT org_id::VARCHAR AS id, trim(max(org_name)) AS organization FROM raw.infobase_votes GROUP BY 1),
        spent AS (
            SELECT year::INTEGER AS year, organization_id, program_id, program_code, standard_object_id, expenditure FROM {voted}
            UNION ALL
            SELECT year::INTEGER, organization_id, program_id, program_code, standard_object_id, expenditure FROM {statutory}
        )
        SELECT 'federal' AS level, s.year || '-' || lpad(((s.year + 1) % 100)::VARCHAR, 2, '0') AS fiscal_year,
            make_date(s.year, 4, 1) AS period_start, n.organization,
            coalesce(trim(p.name_en), s.program_code) AS program, coalesce(c.name_en, 'Not stated') AS category,
            sum(TRY_CAST(s.expenditure AS DECIMAL(18, 2))) AS amount
        FROM spent s JOIN names n ON n.id = s.organization_id
        LEFT JOIN raw.infobase_programs p
            ON p.id::VARCHAR = s.program_id AND p.year = s.year AND p.type = 'program'
        LEFT JOIN {codes} c ON c.type = 'standard_object' AND c.id = s.standard_object_id
        WHERE s.year >= 2015 GROUP BY ALL HAVING amount <> 0 ORDER BY ALL
    """)


# --- Parliaments, governments and members --------------------------------------


def _local(tag):
    """'{namespace}_StartDate' -> 'StartDate'."""
    return tag.rsplit("}", 1)[-1].lstrip("_")


def _fields(element):
    return {_local(child.tag): child for child in element}


def _values(element):
    return {_local(child.tag): child.text for child in element}


def _parlinfo(name):
    files = raw_files("reports", "parlinfo", f"{name}.xml")
    if not files:
        print(f"note    accountability: no ParlInfo {name} file, skipped")
        return None
    return files[0]


def commons_members():
    """[{person_id, name, seats: [(riding, province, start, end)], parties: [...]}] from ParlInfo."""
    path = _parlinfo("members")
    if not path:
        return []
    members = []
    for person in ET.parse(path).getroot():
        fields = _fields(person)
        roles = [_values(role) for role in fields["Roles"]]
        periods = defaultdict(list)
        for role in roles:
            if role.get("StartDate"):
                periods[role["NameEn"]].append(
                    (
                        role["OrganizationLongEn"],
                        role.get("OrganizationProvinceEn"),
                        _day(role["StartDate"]),
                        _day(role.get("EndDate")),
                    )
                )
        # A senator's division is listed as a constituency too, and can change during the term.
        senate = [(start, end or date.max) for _, _, start, end in periods["Senator"]]
        members.append(
            {
                "person_id": fields["PersonId"].text,
                "name": f"{fields['UsedFirstName'].text} {fields['LastName'].text}",
                "seats": [
                    seat
                    for seat in periods["Constituency Member"]
                    if not any(start <= seat[2] < end for start, end in senate)
                ],
                "parties": [(party, start, end) for party, _, start, end in periods["Party Member"]],
            }
        )
    return members


def party_periods(seat_start, seat_end, parties):
    """Split time in a seat by party: [(party, start, end)].

    Parties can overlap at the source (an old provincial membership left open), so on each
    day the one joined last counts.
    """
    days = {seat_start}
    for _, start, end in parties:
        days |= {start} | ({end + timedelta(days=1)} if end else set())
    days = sorted(day for day in days if day >= seat_start and (seat_end is None or day <= seat_end))
    result = []
    for start, following in zip(days, [*days[1:], None], strict=True):
        current = [p for p in parties if p[1] <= start and (p[2] is None or p[2] >= start)]
        party = max(current, key=lambda p: p[1])[0] if current else None
        end = following - timedelta(days=1) if following else seat_end
        if result and result[-1][0] == party:
            result[-1] = (party, result[-1][1], end)
        else:
            result.append((party, start, end))
    return result


def ontario_pages():
    return raw_files("reports", "ola_members", "*.html")


@cache
def _ontario_page(path):
    """What one member page says: (name, riding and party rows, [(office, days)], Parliament headings)."""
    page = _html(path)
    career = page.xpath('//*[starts-with(@id, "collapsemember-career-details")]')
    offices = [
        (" ".join((row.text or "").split()), [_day(time.get("datetime")) for time in row.xpath(".//time")])
        for section in career
        for row in section.xpath('.//div[contains(@class, "views-row")]//p')
    ]
    headings = [_text(heading) for section in career for heading in section.xpath(".//h4")]
    return _text(page.xpath("//h1")[0]).removeprefix("Hon. "), _member_rows(path), offices, headings


def ontario_members():
    """Every MPP since 2003, one row per riding and party, dates inclusive."""
    rows = {}
    for path in ontario_pages():
        for row in _ontario_page(path)[1]:
            # The site ends one period and starts the next on the same day.
            end = row["end_date"] - timedelta(days=1) if row["end_date"] else None
            if row["start_date"] >= date(2003, 1, 1):
                rows[row["slug"], row["parliament"], row["riding"], row["party"], row["start_date"]] = {
                    **row,
                    "end_date": end,
                }
    return list(rows.values())


@_always_runs
def load_members(con):
    """core.member_terms and core.riding_names.

    Federal: 42nd Parliament onward. Toronto: who voted in each council term, with the ward
    from the expense files where one is published; the dates are the term's, not the person's.
    """
    federal = [
        {
            "level": "federal",
            "person_id": member["person_id"],
            "person_name": member["name"],
            "party": party,
            "district": riding.replace("--", "—"),
            "district_key": riding_key(riding),
            "province": province,
            "term": None,
            "start_date": start,
            "end_date": end,
            "date_basis": "person",
        }
        for member in commons_members()
        for riding, province, seat_start, seat_end in member["seats"]
        if seat_end is None or seat_end >= date(2015, 10, 19)
        for party, start, end in party_periods(seat_start, seat_end, member["parties"])
    ]
    ontario = [
        {
            "level": "ontario",
            "person_id": row["slug"],
            "person_name": row["person_name"].removeprefix("Hon. "),
            "party": row["party"],
            "district": row["riding"],
            "district_key": riding_key(row["riding"]),
            "province": None,
            "term": str(row["parliament"]),
            "start_date": row["start_date"],
            "end_date": row["end_date"],
            "date_basis": "person",
        }
        for row in ontario_members()
    ]
    _replace(con, "core.member_terms", federal, "federal", LIBRARY)
    _replace(con, "core.member_terms", ontario, "ontario", ASSEMBLY)
    _replace(con, "core.member_terms", _council_members(con), "toronto")
    _load_riding_names(con)


def _council_members(con):
    terms = {}
    for row in _seed("toronto_governments"):
        first, _ = terms.get(row["term"], (row["start_date"], None))
        terms[row["term"]] = (min(first, row["start_date"]), row["end_date"])
    wards = defaultdict(lambda: defaultdict(list))  # (surname, initial) -> year -> wards
    for row in _rows(
        con,
        """SELECT DISTINCT person_name, district, year(period_start) AS year FROM core.expenses
           WHERE level = 'toronto' AND district IS NOT NULL AND person_name IS NOT NULL ORDER BY ALL""",
    ):
        wards[_short_name(row["person_name"])][row["year"]].append(row["district"])
    found = _rows(
        con,
        """SELECT DISTINCT v.session AS term, b.person_name FROM core.votes v
           JOIN core.vote_ballots b USING (level, vote_id) WHERE v.level = 'toronto' AND b.person_name IS NOT NULL ORDER BY ALL""",
    )
    shared = defaultdict(int)
    for row in found:
        shared[row["term"], _short_name(row["person_name"])] += 1
    result = []
    for row in found:
        if row["term"] not in terms:
            continue
        start, end = terms[row["term"]]
        by_year = wards[_short_name(row["person_name"])]
        # Ward numbers changed with the 2018 election, so the election year itself comes last.
        first = int(start[:4])
        years = [*range(first + 1, int((end or start)[:4]) + 1), first]
        ward = next((by_year[year][-1] for year in years if len(by_year.get(year, [])) == 1), None)
        result.append(
            {
                "level": "toronto",
                "person_id": slug(row["person_name"]),
                "person_name": row["person_name"],
                "party": None,
                "district": ward if shared[row["term"], _short_name(row["person_name"])] == 1 else None,
                "district_key": None,
                "province": None,
                "term": row["term"],
                "start_date": date.fromisoformat(start),
                "end_date": _day(end),
                "date_basis": "council term",
            }
        )
    return result


def _short_name(name):
    """'Norm Kelly' and 'Norman Kelly' -> ('kelly', 'n')."""
    words = _plain(name).replace(".", " ").split()
    return words[-1], words[0][0]


def _load_riding_names(con):
    """Every way the grants write a federal riding -> the key used in core.member_terms.

    A renamed riding is recognized from the ballots, which print the name of the day: the
    same member, on the same day, sat for only one riding.
    """
    keys = {
        row["district_key"]: (row["district_key"], "same")
        for row in _rows(
            con, "SELECT DISTINCT district_key FROM core.member_terms WHERE level = 'federal' ORDER BY ALL"
        )
    }
    by_name = defaultdict(list)
    for row in _rows(
        con,
        "SELECT person_name, district_key, start_date, end_date FROM core.member_terms WHERE level = 'federal'",
    ):
        by_name[_short_name(row["person_name"])].append(row)
    for row in _rows(
        con,
        """SELECT b.person_name, b.district, min(v.vote_date) AS first, max(v.vote_date) AS last
           FROM core.vote_ballots b JOIN core.votes v USING (level, vote_id)
           WHERE level = 'federal' AND b.district IS NOT NULL GROUP BY ALL ORDER BY ALL""",
    ):
        key = riding_key(row["district"])
        if key in keys:
            continue
        seats = {
            seat["district_key"]
            for seat in by_name[_short_name(row["person_name"])]
            if seat["start_date"] <= row["first"] and (seat["end_date"] or date.max) >= row["last"]
        }
        if len(seats) == 1:
            keys[key] = (seats.pop(), "renamed, from ballots")
    for row in _seed("riding_aliases"):
        target = riding_key(row["riding"])
        if target in keys:
            keys.setdefault(riding_key(row["published_name"]), (keys[target][0], "spelling"))
    published = _rows(
        con,
        "SELECT DISTINCT district AS name FROM core.grants WHERE level = 'federal' AND district IS NOT NULL ORDER BY 1",
    )
    rows = []
    for row in published:
        district_key, basis = keys.get(riding_key(row["name"]), (None, "unmatched"))
        rows.append({"published_name": row["name"], "district_key": district_key, "basis": basis})
    _replace(con, "core.riding_names", rows)


@_always_runs
def load_governments(con):
    """core.governments: one row per leader, Parliament or council term, and majority."""
    _replace(con, "core.governments", _federal_governments(), "federal", LIBRARY)
    _replace(con, "core.governments", _ontario_governments(), "ontario", ASSEMBLY)
    _replace(
        con,
        "core.governments",
        [
            {
                "level": "toronto",
                "start_date": _day(row["start_date"]),
                "end_date": _day(row["end_date"]),
                "leader": row["leader"],
                "leader_title": "Mayor",
                "party": None,
                "term": row["term"],
                "is_majority": None,
                "note": row["note"],
                "source_url": row["date_source_url"],
            }
            for row in _seed("toronto_governments")
        ],
        "toronto",
        CITY,
    )


def government_periods(leaders, elections):
    """Cut each leader's time at general elections: [(leader index, start, end, election)].

    leaders: [(start, end)]; elections: {election day: label}, any order. A leader who lost
    an election stays in office for some days after it; those days stay with the old Parliament.
    """
    days = sorted(elections)
    result = []
    for index, (start, end) in enumerate(leaders):
        cuts = [
            day
            for day in days
            if day > start and (end is None or (end - day).days > 60)  # longer than any handover
        ]
        current = max((day for day in days if day <= start), default=None)
        for begin, following in zip([start, *cuts], [*cuts, None], strict=True):
            label = elections.get(begin if begin in cuts else current)
            result.append((index, begin, following - timedelta(days=1) if following else end, label))
    return result


def _majority_rows(row, first_day, seats_on):
    """Split a government's row when it gains or loses a majority of all seats.

    seats_on(day) -> (government seats, all seats). Only the first change is marked, because
    a few vacancies can move the count back and forth.
    """
    own, total = seats_on(first_day)
    row["is_majority"] = own * 2 > total
    day = max(row["start_date"], first_day)
    last = row["end_date"] or date.today()
    while day <= last:
        now, _ = seats_on(day)
        # Losing members to vacancies is not losing the majority won at the election.
        if not row["is_majority"] and now * 2 > total:
            return [
                {**row, "end_date": day - timedelta(days=1)},
                {
                    **row,
                    "start_date": day,
                    "is_majority": True,
                    "note": "Gained a majority of seats between elections, through by-elections or members changing party.",
                },
            ]
        day += timedelta(days=1)
    return [row]


def _federal_governments():
    parliaments, ministers = _parlinfo("parliaments"), _parlinfo("prime-ministers")
    if not parliaments or not ministers:
        return []
    details = {}
    for parliament in ET.parse(parliaments).getroot():
        values = _values(parliament)
        election = _day(values.get("GeneralElectionDate"))
        if election:
            details[election] = {
                "number": values["Number"],
                "opened": _day(values["StartDate"]),
                "is_majority": values["IsMajorityGovernment"] == "true",
            }
    leaders = {}
    for person in ET.parse(ministers).getroot():
        fields = _fields(person)
        roles = [_values(role) for role in fields["Roles"]]
        for role in roles:
            end = _day(role.get("EndDate"))
            if role["NameEn"] == "Prime Minister" and (end is None or end >= EARLIEST):
                start = _day(role["StartDate"])
                parties = [
                    (r["OrganizationLongEn"], _day(r["StartDate"]), _day(r.get("EndDate")))
                    for r in roles
                    if r["NameEn"] == "Party Member" and r.get("StartDate")
                ]
                party = party_periods(start, start, parties)[0][0]
                # "Stephen Joseph Harper" -> "Stephen Harper", as each one is known.
                name = f"{fields['UsedFirstName'].text.split()[0]} {fields['LastName'].text}"
                leaders[start] = (start, end, name, party)
    leaders = [leaders[start] for start in sorted(leaders)]
    seats = [
        (party, start, end)
        for member in commons_members()
        for _, _, seat_start, seat_end in member["seats"]
        for party, start, end in party_periods(seat_start, seat_end, member["parties"])
    ]
    rows = []
    for index, start, end, election in government_periods(
        [leader[:2] for leader in leaders], {day: day for day in details}
    ):
        if end and end < EARLIEST:
            continue
        info, (_, _, name, party) = details[election], leaders[index]
        row = {
            "level": "federal",
            "start_date": start,
            "end_date": end,
            "leader": name,
            "leader_title": "Prime Minister",
            "party": party,
            "term": info["number"],
            "is_majority": info["is_majority"],
            "note": None,
            "source_url": f"{PARLINFO}/parliament/parliaments",
        }

        def seats_on(day, party=party):
            sitting = [p for p, first, last in seats if first <= day and (last is None or last >= day)]
            return sitting.count(party), len(sitting)

        # The member file covers the 42nd Parliament onward; before that, ParlInfo's own flag.
        covered = int(info["number"]) >= 42 and seats_on(info["opened"])[1] > 300
        rows += _majority_rows(row, info["opened"], seats_on) if covered else [row]
    return rows


def _ontario_roles():
    """Offices held by MPPs: [{person_name, slug, title, start_date, end_date}], dates inclusive."""
    roles = {}
    for path in ontario_pages():
        name, _, offices, _ = _ontario_page(path)
        for title, days in offices:
            if title and days:
                end = days[1] - timedelta(days=1) if len(days) > 1 else None
                # The same office is listed under each Parliament it ran through.
                roles[path.stem, title, days[0]] = {
                    "slug": path.stem,
                    "person_name": name,
                    "title": title,
                    "start_date": days[0],
                    "end_date": end,
                }
    return list(roles.values())


def _ontario_parliaments():
    """{election day: (number, first sitting day)}.

    Each member page gives a Parliament's dates; its election is the day most members' seats began.
    """
    opened, starts = {}, defaultdict(lambda: defaultdict(int))
    for path in ontario_pages():
        for heading in _ontario_page(path)[3]:
            match = re.match(r"(\d+)\w\w Parliament \((\w+ \d+, \d{4})", heading)
            if match:
                opened[int(match[1])] = match[2]
    for row in ontario_members():
        starts[row["parliament"]][row["start_date"]] += 1
    parliaments = {}
    for number, days in starts.items():
        if number in opened:
            election = max(days, key=lambda day: (days[day], day))
            parliaments[election] = (number, _long_date(opened[number]))
    return parliaments


def _long_date(text):
    """'June 4, 2025' -> date."""
    return datetime.strptime(text, "%B %d, %Y").date()


def _ontario_governments():
    members = ontario_members()
    parliaments = _ontario_parliaments()
    terms = {}  # one Premier's back-to-back appointments are one term of office
    for role in sorted(
        (role for role in _ontario_roles() if role["title"] == "Premier"), key=lambda role: role["start_date"]
    ):
        last = terms.get(role["slug"])
        if last and last["end_date"] and (role["start_date"] - last["end_date"]).days <= 1:
            last["end_date"] = role["end_date"]
        else:
            terms[role["slug"]] = dict(role)
    leaders = [t for t in terms.values() if t["end_date"] is None or t["end_date"] >= EARLIEST]
    rows = []
    for index, start, end, info in government_periods(
        [(leader["start_date"], leader["end_date"]) for leader in leaders], parliaments
    ):
        if info is None or (end and end < EARLIEST):
            continue
        number, opened = info
        leader = leaders[index]
        party = next(
            (
                row["party"]
                for row in members
                if row["slug"] == leader["slug"]
                and row["start_date"] <= (end or date.today())
                and (row["end_date"] is None or row["end_date"] >= start)
            ),
            None,
        )

        def seats_on(day, party=party):
            sitting = {
                row["slug"]: row["party"]
                for row in members
                if row["start_date"] <= day and (row["end_date"] is None or row["end_date"] >= day)
            }
            return list(sitting.values()).count(party), len(sitting)

        row = {
            "level": "ontario",
            "start_date": start,
            "end_date": end,
            "leader": leader["person_name"],
            "leader_title": "Premier",
            "party": party,
            "term": str(number),
            "is_majority": None,
            "note": None,
            "source_url": OLA,
        }
        rows += _majority_rows(row, opened, seats_on)
    return rows


# --- Ministers ----------------------------------------------------------------

# "President" is left out: at this source it is an agency's senior official, not a politician.
MINISTER_ROLES = {"Minister", "Minister of State", "Associate Minister", "Secretary of State"}
# These answer to Parliament itself, or are Parliament, so no minister is named beside them.
NO_MINISTER = {"Agents Of Parliament", "Parliamentary Entities"}


@_always_runs
def load_ministers(con):
    """core.ministers, and core.organization_ministers through seeds/minister_portfolios.csv.

    Federal departments take the ministers the seed lists for their InfoBase portfolio.
    Agencies take their portfolio's, with link 'portfolio': they report through that
    minister but many decide for themselves. Ontario ministers are matched on their title,
    which is the ministry's name.
    """
    federal = _federal_ministers()
    ontario = [
        role
        for role in _ontario_roles()
        if re.match(r"(Associate )?(Minister|Premier$|Attorney|Solicitor|President of the T)", role["title"])
        and (role["end_date"] is None or role["end_date"] >= EARLIEST)
    ]
    parties = defaultdict(list)
    for row in ontario_members():
        parties[row["slug"]].append(row)
    ontario = [
        {
            "level": "ontario",
            "person_name": role["person_name"],
            "party": next(
                (
                    row["party"]
                    for row in parties[role["slug"]]
                    if row["start_date"] <= (role["end_date"] or date.today())
                    and (row["end_date"] is None or row["end_date"] >= role["start_date"])
                ),
                None,
            ),
            "role": "Associate Minister" if role["title"].startswith("Associate") else "Minister",
            "title": role["title"],
            "minister_organization": None,
            "portfolio": role["title"],
            "is_acting": False,
            "start_date": role["start_date"],
            "end_date": role["end_date"],
            "source_url": f"{OLA}/all/{role['slug']}",
        }
        for role in ontario
    ]
    _replace(con, "core.ministers", federal, "federal", LIBRARY)
    _replace(con, "core.ministers", ontario, "ontario", ASSEMBLY)
    seed = _seed("minister_portfolios")
    _replace(con, "core.organization_ministers", _federal_links(con, federal, seed), "federal")
    _replace(con, "core.organization_ministers", _ontario_links(con, ontario, seed), "ontario")


def _federal_ministers():
    path = _parlinfo("ministers")
    rows = []
    for _, element in ET.iterparse(path) if path else []:
        if element.tag != "OrganizationMemberForWeb":
            continue
        values = _values(element)
        end = _day(values["EndDate"])
        if values["NameEn"] in MINISTER_ROLES and (end is None or end >= EARLIEST):
            last, _, first = values["LastFirstName"].partition(", ")
            rows.append(
                {
                    "level": "federal",
                    # "Flaherty, James (Jim) Michael" -> "Jim Flaherty", the name in use.
                    "person_name": f"{(re.search(r'\((.+?)\)', first) or [first, first])[1]} {last}",
                    "party": values.get("PartyEn"),
                    "role": values["NameEn"],
                    "title": " ".join((values.get("ToBeStyledAsEn") or values["NameEn"]).split()),
                    "minister_organization": values["OrganizationNameEn"],
                    "portfolio": (values.get("PortFolioEn") or "").strip() or None,
                    "is_acting": values["IsActing"] == "true",
                    "start_date": _day(values["StartDate"]),
                    "end_date": end,
                    "source_url": f"{PARLINFO}/departmentscommittees/departmentsroles",
                }
            )
        element.clear()
    return rows


def _link(minister, organization_id, link, period):
    return {
        "level": minister["level"],
        "organization_id": organization_id,
        "person_name": minister["person_name"],
        "party": minister["party"],
        "title": minister["title"],
        "link": link,
        "start_date": period[0],
        "end_date": period[1],
    }


def _federal_links(con, ministers, seed):
    tables = _infobase_tables(con)
    if not tables or not ministers:
        return []
    by_portfolio = defaultdict(list)
    for minister in ministers:
        by_portfolio[minister["minister_organization"], minister["portfolio"]].append(minister)
    wanted = defaultdict(list)  # (scope, name) -> ministers
    for row in seed:
        if row["level"] == "federal":
            found = by_portfolio[row["minister_organization"], row["minister_portfolio"]]
            # A department's own post: its ministers of state are not answerable for all of it.
            wanted[row["scope"], row["scope_name"]] += [
                m for m in found if row["scope"] == "organization" or m["role"] == "Minister"
            ]
    organizations = _rows(
        con,
        f"""SELECT c.organization_id, c.name, c.kind, o.year::INTEGER AS year, m.name_en AS ministry
            FROM core.organizations c
            JOIN {tables[0]} o ON o.id = c.organization_id
            JOIN {tables[1]} m ON m.type = 'ministry' AND m.id = o.ministry_id
            WHERE c.level = 'federal' AND o.year::INTEGER >= {EARLIEST.year} ORDER BY ALL""",
    )
    links, done = [], set()
    newest = max((row["year"] for row in organizations), default=None)
    for row in organizations:
        own = wanted.get(("organization", row["name"]))
        if row["kind"] in NO_MINISTER:
            continue
        if own is not None:
            if row["organization_id"] not in done:
                done.add(row["organization_id"])
                links += [
                    _link(m, row["organization_id"], "department", (m["start_date"], m["end_date"]))
                    for m in own
                ]
            continue
        is_department = row["name"].startswith("Department") or row["name"] in (
            "Treasury Board Secretariat",
            "Canada Revenue Agency",
        )
        # The newest year's portfolios are taken to hold until a newer list says otherwise.
        year = (date(row["year"], 4, 1), None if row["year"] == newest else date(row["year"] + 1, 3, 31))
        for m in wanted[("ministry", row["ministry"])]:
            period = overlap(year, (m["start_date"], m["end_date"]))
            if period:
                links.append(
                    _link(m, row["organization_id"], "department" if is_department else "portfolio", period)
                )
    return _join_years(links)


def _join_years(links):
    """Merge a minister's back-to-back years into one period."""
    merged = {}
    for link in sorted(links, key=lambda row: row["start_date"]):
        key = (link["organization_id"], link["person_name"], link["title"], link["link"])
        last = merged[key][-1] if key in merged else None
        if last and last["end_date"] and (link["start_date"] - last["end_date"]).days <= 1:
            last["end_date"] = link["end_date"] and max(link["end_date"], last["end_date"])
        elif last and (last["end_date"] is None or last["end_date"] >= link["start_date"]):
            continue  # one minister listed twice under two names of a post
        else:
            merged.setdefault(key, []).append(dict(link))
    return [link for group in merged.values() for link in group]


def _ontario_links(con, ministers, seed):
    ids = {
        row["name_key"]: row["organization_id"]
        for row in _rows(
            con,
            "SELECT DISTINCT name_key, organization_id FROM core.organization_names "
            "WHERE level = 'ontario' AND organization_id IS NOT NULL ORDER BY ALL",
        )
    }
    by_title = defaultdict(set)
    for row in seed:
        if row["level"] == "ontario" and name_key(row["scope_name"]) in ids:
            by_title[row["minister_portfolio"]].add(ids[name_key(row["scope_name"])])
    links = []
    for minister in ministers:
        if minister["role"] != "Minister":
            continue
        title = minister["title"]
        found = set(by_title.get(title, ()))
        found |= {ids[key] for key in (name_key(re.sub(r"^Minister (of|for) ", "", title)),) if key in ids}
        links += [
            _link(minister, organization_id, "department", (minister["start_date"], minister["end_date"]))
            for organization_id in sorted(found)
        ]
    return _join_years(links)


# --- Money bills and votes ----------------------------------------------------

# kind -> what it is. The order is the order in which titles are tested.
KINDS = {
    "appropriation": "Lets the government spend: an appropriation or supply act",
    "budget_implementation": "Puts a budget or economic statement into law",
    "payment": "Authorizes one-off payments",
    "tax": "Changes the Income Tax Act or Excise Tax Act",
    "budget_motion": "Approves the budget as a whole",
    "estimates": "Approves spending estimates",
    "ways_and_means": "Allows a tax bill to be introduced",
    "city_budget": "The City's operating and capital budgets",
    "city_rates": "Water, waste and parking budgets and rates",
    "city_tax": "Property tax rates",
}
BILL_RULES = [
    (
        "appropriation",
        r"^appropriation act|certain sums? of money for the (federal )?public administration|^supply act\b|^interim appropriation",
    ),
    (
        "budget_implementation",
        r"^(an|a second|a third) act to implement certain provisions of the .*\b(budget|economic)|\(budget measures\)"
        r"|^an act to implement budget measures",
    ),
    ("payment", r"payments? to be made out of the consolidated revenue fund"),
    ("tax", r"^an act to amend the .*\b(income|excise) tax act"),
]
MOTION_RULES = [
    ("budget_motion", r"^budgetary policy|approves in general the budgetary policy"),
    ("estimates", r"^concurrence in .*(estimates|interim supply)"),
    ("ways_and_means", r"^ways and means motion"),
]
CITY_RULES = [
    ("city_rates", r"^20\d\d rate supported budgets?\b"),
    (
        "city_budget",
        r"^20\d\d (capital|operating)( and (operating|capital))? budgets?( -| and 20|$)|^budget implementation including property tax",
    ),
    ("city_tax", r"^20\d\d (education )?property tax"),
]
# A yes on one of these can be a vote against the measure, or about time.
PROCEDURE = r"amendment|allocation of time|time allocation|allocation for|closure|recommittal|previous question|adjourn"


def classify(text, rules):
    """The first kind whose pattern a title matches, or None."""
    return next((kind for kind, pattern in rules if re.search(pattern, text or "", re.I)), None)


def fiscal_year_of(day):
    start = day.year if day.month >= 4 else day.year - 1
    return f"{start}-{(start + 1) % 100:02d}"


def money_year(kind, title, introduced):
    """(fiscal year, how we know) for a federal or Ontario money measure.

    'stated': the title gives the year. 'budget date': a budget tabled from January to March is
    for the year about to start; one from April on is for the year under way. 'introduced':
    the year the bill was brought in.
    """
    if match := re.search(r"year ending March 31, (\d{4})", title):
        return fiscal_year_of(date(int(match[1]), 3, 31)), "stated"
    # The bill text gives April 1 to March 31 of the title's year (checked for 2023 to 2026).
    if match := re.search(r"^Supply Act, (\d{4})", title):
        return fiscal_year_of(date(int(match[1]), 3, 31)), "stated"
    if match := re.search(r"tabled in Parliament on (\w+ \d+, \d{4})", title):
        return _budget_year(_long_date(match[1])), "budget date"
    if introduced is None:
        return None, None
    # Interim supply voted before April is for the year about to start, like a budget.
    if kind in ("budget_implementation", "budget_motion") or re.search("interim supply", title, re.I):
        return _budget_year(introduced), "introduced"
    # Until 2025 most estimates votes do not say which estimates. Before April that could be the
    # last supplementary estimates of one year or the first money of the next.
    if kind == "estimates" and introduced.month <= 3 and not re.search("supplementary", title, re.I):
        return None, None
    return fiscal_year_of(introduced), "introduced"


def _budget_year(day):
    return fiscal_year_of(date(day.year, 4, 1)) if day.month <= 3 else fiscal_year_of(day)


def vote_stage(subject):
    """Which step of a bill a recorded vote was, and whether it decided the measure."""
    if re.search(PROCEDURE, subject, re.I):
        return "amendment or procedure", False
    for stage, pattern in (
        ("second reading", r"\b(2nd|second) reading"),
        ("third reading", r"\b(3rd|third) reading"),
        ("report stage", r"concurrence at report stage"),
    ):
        if re.search(pattern, subject, re.I):
            return stage, True
    return "other", False


@_always_runs
def load_money_votes(con):
    """core.money_items and core.money_votes: measures that raise or spend public money.

    Chosen by title, so a bill whose title does not say it spends money is missed. Tax and
    payment bills count only when the government brought them in.
    """
    has_long_titles = con.execute(
        "SELECT 1 FROM duckdb_tables() WHERE schema_name = 'raw' AND table_name = 'legisinfo_bills'"
    ).fetchone()
    long_titles = (
        "(SELECT ParliamentNumber || '-' || SessionNumber || '/' || NumberCode AS bill_id, trim(LongTitleEn) AS long_title "
        "FROM raw.legisinfo_bills)"
        if has_long_titles
        else "(SELECT NULL AS bill_id, NULL AS long_title WHERE false)"
    )
    items, votes = {}, []
    for bill in _rows(
        con,
        f"""SELECT b.*, l.long_title FROM core.bills b LEFT JOIN {long_titles} l
                ON b.level = 'federal' AND l.bill_id = b.bill_id
            WHERE b.level IN ('federal', 'ontario') ORDER BY b.level, b.bill_id""",
    ):
        titles = [title for title in (bill["title"], bill["long_title"]) if title]
        kind = next((k for k in (classify(title, BILL_RULES) for title in titles) if k), None)
        if not kind or not re.search("government", bill["bill_type"] or "", re.I):
            continue
        year, basis = money_year(
            kind, " ".join(reversed(titles)) if len(titles) > 1 else titles[0], bill["introduced_date"]
        )
        items[bill["level"], bill["bill_id"]] = {
            "level": bill["level"],
            "item_id": bill["bill_id"],
            "session": bill["session"],
            "number": bill["number"],
            "title": bill["title"],
            "kind": kind,
            "fiscal_year": year,
            "fiscal_year_basis": basis,
            "status": bill["status"],
            "introduced_date": bill["introduced_date"],
            "latest_date": bill["latest_date"],
        }
    for vote in _rows(
        con,
        "SELECT * FROM core.votes WHERE level IN ('federal', 'ontario') ORDER BY level, vote_date, vote_id",
    ):
        subject = vote["subject"] or ""
        item_id = f"{vote['session']}/{vote['bill_number']}"
        if (vote["level"], item_id) in items:
            stage, decides = vote_stage(subject)
        else:
            kind = classify(re.sub(r"^Motion that this House ", "", subject), MOTION_RULES)
            if not kind or vote["bill_number"]:
                continue
            decides = not re.search(PROCEDURE, subject, re.I)
            stage = "motion" if decides else "amendment or procedure"
            year, basis = money_year(kind, subject, vote["vote_date"])
            # A budget motion's amendments belong to the same item; other motions stand alone.
            item_id = (
                f"{vote['session']}/budget-{year}" if kind == "budget_motion" else f"motion/{vote['vote_id']}"
            )
            item = items.setdefault(
                (vote["level"], item_id),
                {
                    "level": vote["level"],
                    "item_id": item_id,
                    "session": vote["session"],
                    "number": None,
                    "title": f"Budget motion, {year}" if kind == "budget_motion" else subject,
                    "kind": kind,
                    "fiscal_year": year,
                    "fiscal_year_basis": basis,
                    "status": None,
                    "introduced_date": vote["vote_date"],
                    "latest_date": vote["vote_date"],
                },
            )
            item["latest_date"] = vote["vote_date"]
            if decides:
                item["status"] = vote["result"]
        votes.append(
            {
                "level": vote["level"],
                "vote_id": vote["vote_id"],
                "item_id": item_id,
                "stage": stage,
                "decides": decides,
            }
        )
    _add_city_items(con, items, votes)
    _replace(con, "core.money_items", list(items.values()))
    _replace(con, "core.money_votes", votes)


def _add_city_items(con, items, votes):
    """City Council agenda items on the budget. The year is the one in the title."""
    if not con.execute(
        "SELECT 1 FROM duckdb_tables() WHERE schema_name = 'raw' AND table_name = 'toronto_vote_details'"
    ).fetchone():
        return
    for vote in _rows(
        con,
        """SELECT v.*, d.agenda_item, d.agenda_year, d.motion_type
           FROM core.votes v JOIN raw.toronto_vote_details d USING (vote_id)
           WHERE v.level = 'toronto' AND v.body = 'City Council' AND d.agenda_item IS NOT NULL
           ORDER BY v.vote_date NULLS LAST, v.vote_id""",
    ):
        # Subjects are "<title> - <motion type>".
        title = (vote["subject"] or "").removesuffix(f" - {vote['motion_type']}")
        kind = classify(title, CITY_RULES)
        if not kind:
            continue
        stated = re.match(r"20\d\d", title)
        item = items.setdefault(
            ("toronto", vote["agenda_item"]),
            {
                "level": "toronto",
                "item_id": vote["agenda_item"],
                "session": vote["session"],
                "number": vote["agenda_item"],
                "title": title,
                "kind": kind,
                "fiscal_year": stated[0] if stated else str(vote["agenda_year"]),
                "fiscal_year_basis": "stated" if stated else "agenda year",
                "status": None,
                "introduced_date": None,
                "latest_date": None,
            },
        )
        if vote["vote_date"]:
            item["latest_date"] = max(vote["vote_date"], item["latest_date"] or vote["vote_date"])
        votes.append(
            {
                "level": "toronto",
                "vote_id": vote["vote_id"],
                "item_id": vote["agenda_item"],
                "stage": vote["motion_type"] or "other",
                "decides": bool(re.match("adopt item", vote["motion_type"] or "", re.I)),
            }
        )


# In this order: ministers need organizations, and riding names need member terms.
LOADERS = {
    "organizations": load_organizations,
    "program_objects": load_program_objects,
    "members": load_members,
    "governments": load_governments,
    "ministers": load_ministers,
    "money_votes": load_money_votes,
}
