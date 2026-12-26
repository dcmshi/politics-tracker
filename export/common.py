"""Shared by every page: the database wrapper, inflation adjustment and JSON block builders."""

import re
from datetime import date, datetime, timedelta
from decimal import Decimal
from functools import cached_property
from pathlib import Path

import duckdb

from export.config import (
    BREAKS,
    CALENDAR_YEARS,
    DUPLICATE_MIN_VALUE,
    FARE_BASE_YEARS,
    GOVERNMENTS,
    MIN_TRIPS,
    NAME_KINDS,
    PARTY_NAMES,
    PERIOD_NOTES,
    RAW_LISTS,
    RAW_SOURCES,
    RECORD_DAYS,
    SIGNAL_RULES,
    WINDOW,
)
from export.held import Guarded, check, refuse
from export.sources import BASES, SOURCES

ROOT = Path(__file__).resolve().parent.parent
QUERIES = Path(__file__).with_name("queries")


class Database:
    """Read-only access to the DuckDB file, plus the temporary views the queries share.

    It cannot read data whose publisher has not agreed to its reuse: see export/held.py.
    """

    def __init__(self, path):
        if not Path(path).exists():
            raise SystemExit(f"No database at {path}. Run the loaders first: uv run python -m ingest")
        self.con = Guarded(duckdb.connect(str(path), read_only=True))
        # One thread-independent order for text aggregates such as mode() and any_value().
        self.con.execute("SET preserve_insertion_order = true; SET threads = 1")
        self.tables = {
            f"{schema}.{name}"
            for schema, name in self.con.execute(
                "SELECT schema_name, table_name FROM duckdb_tables() WHERE schema_name <> 'held'"
            ).fetchall()
        }
        check(self.con, self.tables)
        self._ready = set()
        self._built = {}

    def once(self, build):
        """build(db), worked out the first time it is asked for: for results several pages share."""
        if build not in self._built:
            self._built[build] = build(self)
        return self._built[build]

    def has(self, table):
        """True if a table exists and has rows."""
        return (
            table in self.tables and self.con.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone() is not None
        )

    def sql(self, name, **names):
        """A query's text; ``names`` replaces {placeholders}, which are never user input."""
        text = (QUERIES / f"{name}.sql").read_text(encoding="utf-8")
        for key, value in names.items():
            text = text.replace("{" + key + "}", value)
        return text

    def setup(self, *names):
        """Create shared temporary tables once. They live in memory, not in the file."""
        for name in names:
            if name in self._ready:
                continue
            extra = {}
            if name == "named":
                extra = {
                    "labels": " ".join(
                        f"WHEN '{kind}' THEN '{found.label}'" for kind, found in NAME_KINDS.items()
                    ),
                    "contracts": self._absent(
                        "core.contracts",
                        {"organization_name_kind": "VARCHAR", "vendor_name_kind": "VARCHAR"},
                    ),
                    "grants": self._absent(
                        "core.grants", {"recipient_name_kind": "VARCHAR", "program_from": "VARCHAR"}
                    ),
                    "payments": self._absent("core.payments", {"payee_name_kind": "VARCHAR"}),
                }
            if name == "contracts":
                self.setup("named")
            if name == "transit_tests":
                extra = {
                    "min_trips": str(MIN_TRIPS),
                    "base_first": str(FARE_BASE_YEARS[0]),
                    "base_last": str(FARE_BASE_YEARS[1]),
                    "quantile": str(SIGNAL_RULES["peer_quantile"]),
                }
            if name == "dated_votes":
                columns = {
                    "vote_date_end": "DATE",
                    "likely_date": "DATE",
                    "likely_date_end": "DATE",
                    "date_found_by": "VARCHAR",
                }
                extra["absent"] = self._absent("core.votes", columns)
            if name == "votes":
                self.setup("dated_votes")
                extra["vote_details"] = (
                    "raw.toronto_vote_details"
                    if "raw.toronto_vote_details" in self.tables
                    else "(SELECT NULL AS vote_id, NULL AS agenda_item, NULL AS agenda_year, NULL AS motion_type WHERE false)"
                )
            if name == "record_days":
                extra = self._record_tables()
            if name == "approved_money":
                votes = "raw.infobase_votes"
                extra["votes"] = (
                    votes
                    if votes in self.tables
                    else "(SELECT NULL AS org_name, NULL AS fy_ef, NULL AS description, NULL AS vote_and_statutory, "
                    "NULL AS authorities, NULL AS expenditures WHERE false)"
                )
            if name == "possible_duplicates":
                self.setup("suspect_awards", "vendor_key", "contracts")
                extra["least"] = str(DUPLICATE_MIN_VALUE)
            self.con.execute(self.sql(f"setup_{name}", **extra))
            self._ready.add(name)

    def _absent(self, table, columns):
        """SQL for the columns, {name: type}, that a database loaded before they were added lacks."""
        present = {row[0] for row in self.con.execute(f"DESCRIBE {table}").fetchall()}
        return "".join(f", NULL::{kind} AS {name}" for name, kind in columns.items() if name not in present)

    def _record_tables(self):
        """The parts of setup_record_days.sql that follow from config.RECORD_DAYS, RAW_SOURCES and RAW_LISTS."""
        parts = [
            f"SELECT source, '{table}', {'NULL' if table in CALENDAR_YEARS else 'level'}, {day}, count(*), true FROM {table} GROUP BY ALL"
            for table, day in RECORD_DAYS.items()
            if table in self.tables  # a database loaded before a table was added does not have it
        ] + [
            f"SELECT '{source}', '{table}', NULL, make_date({year}::INTEGER, 12, 31), count(*), false FROM {table} "
            f"WHERE {rows} AND make_date({year}::INTEGER, 12, 31) <= (SELECT last_day FROM loaded) GROUP BY ALL"
            for source, (table, year, rows) in RAW_SOURCES.items()
            if table in self.tables
        ]
        parts += [
            f"SELECT '{source}', '{table}', NULL, {day}, count(*), false FROM {table} WHERE {day} IS NOT NULL GROUP BY ALL"
            for source, (table, day) in RAW_LISTS.items()
            if table in self.tables
        ]
        # Lines for a period, not records: a plan counts only for a source that publishes nothing else.
        known = "SELECT source FROM core.finances WHERE measure IN ('actual', 'estimate')"
        # Their years do not all start when their government's do: a tax year in January, a school year in September.
        year = "CASE WHEN grain = 'year' THEN CASE month(period_start) WHEN 1 THEN 'calendar' WHEN 9 THEN 'from September' ELSE 'from April' END ELSE level END"

        for table, rows in {
            "core.finances": f"measure IN ('actual', 'estimate') OR source NOT IN ({known})",
            "core.counts": "true",
        }.items():
            if table in self.tables:
                parts.append(
                    f"SELECT source, '{table}', {year}, period_end, count(*), false FROM {table} WHERE {rows} GROUP BY ALL"
                )
        budgets = [basis.source for basis in BASES.values() if basis.source and basis.measure == "budget"]
        return {
            "records": "".join(f"UNION ALL {part}\n    " for part in parts),
            "budgets": ", ".join(f"'{source}'" for source in budgets),
        }

    def rows(self, name, params=None, **names):
        """Run queries/<name>.sql and return its rows as dicts.

        Money is stored as exact decimals, so the database's sums do not depend on the order
        of the rows. They become floats only here, once added up.
        """
        cursor = self.con.execute(self.sql(name, **names), params or {})
        columns = [column[0] for column in cursor.description]
        return [
            {
                column: float(value) if isinstance(value, Decimal) else value
                for column, value in zip(columns, row, strict=True)
            }
            for row in cursor.fetchall()
        ]

    def _value(self, query, params=None):
        """The single value a query returns, or None if it returns no row."""
        row = self.con.execute(query, params).fetchone()
        return row[0] if row else None

    def newest(self, source):
        """Last day covered by a spending source's actual figures."""
        return self._value(
            "SELECT max(period_end) FROM core.spending WHERE source = ? AND measure = 'actual'", [source]
        )

    def meta(self):
        """The database's own load time, so an unchanged database gives unchanged files."""
        loaded = self._value("SELECT max(loaded_at) FROM core.load_log") or datetime(1970, 1, 1)
        return {
            "schema_version": 1,
            "generated_at": loaded.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "is_sample": False,
        }

    @cached_property
    def last_day(self):
        """The day the data was loaded. A record dated later is not counted in any period."""
        return self._value("SELECT max(loaded_at)::DATE FROM core.load_log") or date.max

    @cached_property
    def through(self):
        """{source: last day it covers}, leaving out records dated after they were loaded."""
        self.setup("record_days")
        return dict(
            self.con.execute(
                "SELECT source, max(day) FROM record_days WHERE NOT is_ahead GROUP BY source ORDER BY source"
            ).fetchall()
        )

    def reached(self, day):
        """A last day covered, or None if it was still to come when the data was loaded."""
        return day if day and day <= self.last_day else None

    @cached_property
    def coverage(self):
        """{source: first days of the years it covers}."""
        self.setup("record_days")
        years = {}
        for row in self.rows("coverage"):
            years.setdefault(row["source"], []).append(row["year_start"])
        return years

    def ref(self, source, as_of=None, caveat=None, extra="", basis=None, money=True):
        """The footer entry of a chart, table or number: where it comes from and how it counts.

        ``caveat`` replaces the source's own; ``extra`` is added to it. ``as_of`` is the newest day
        in the block when that is not the newest of the source. ``basis`` is a key of BASES when the
        source is counted another way than usual. ``money=False``: the block shows no dollars.
        A budget for a year that is not over has no newest day: ``covers`` says which years it is for.
        """
        refuse(source)
        info = SOURCES.get(source)  # None for a loader export/sources.py does not describe yet
        words = [caveat if caveat is not None else info["caveat"], info["always"]] if info else []
        found = BASES[basis or info["basis"]] if info and money and (basis or info["basis"]) else None
        years = self.coverage.get(source, [])
        return {
            "name": info["name"] if info else source,
            "url": info["url"] if info else "",
            "as_of": iso(self.reached(as_of or self.through.get(source))),
            "covers": year_ranges(years) if len(years) > 1 else None,
            "caveat": " ".join(filter(None, [*(self.fill(text) for text in words), extra])) or None,
            "basis": basis_block(found) if found else None,
        }

    def fill(self, text):
        """A caveat with its {placeholders} worked out from the data."""
        from export.facts import FACTS  # which uses this module

        filled = re.sub(r"\{(\w+)\}", lambda name: self.once(FACTS[name[1]]), text or "")
        return " ".join(filled.split())  # one with nothing to report leaves a gap

    @cached_property
    def deflator(self):
        return Deflator(self.con)

    @cached_property
    def sectors(self):
        """Sector name -> id used by the website, in the order of core.sectors."""
        if "core.sectors" not in self.tables:
            return {}
        names = [
            row[0]
            for row in self.con.execute("SELECT sector FROM core.sectors ORDER BY sort_order").fetchall()
        ]
        return {name: sector_key(name) for name in names}

    @cached_property
    def contract_years(self):
        """Newest complete contract year per level, and the last fully reported day."""
        self.setup("suspect_awards", "vendor_key", "contracts")
        result = {}
        for row in self.rows("contracts_through"):
            through = row["through"]
            if row["level"] == "toronto":
                complete = date(
                    through.year if (through.month, through.day) == (12, 31) else through.year - 1, 1, 1
                )
            else:
                year_end = date(through.year, 3, 31)
                complete = date(through.year - 1 if through >= year_end else through.year - 2, 4, 1)
            result[row["level"]] = {"through": through, "complete": complete}
        return result


def sector_key(name):
    """'Social services and housing' -> 'social_services_and_housing'."""
    return re.sub(r"[^a-z]+", "_", name.lower()).strip("_")


def slug(text):
    """A name as part of an address: 'Road & Sidewalk' -> 'road-sidewalk'."""
    return re.sub(r"[^\w]+", "-", text.lower()).strip("-_") or "not-stated"


def party_name(published):
    """The everyday name of a party. None stays None."""
    return PARTY_NAMES.get(published, (published,))[0]


# --- Dates and labels ---------------------------------------------------------


def year_after(day, years=1):
    return date(day.year + years, day.month, day.day)


def year_end(start):
    return year_after(start) - timedelta(days=1)


def year_label(start):
    """2024-04-01 -> '2024-25'; 2024-01-01 -> '2024'."""
    return str(start.year) if start.month == 1 else f"{start.year}-{(start.year + 1) % 100:02d}"


def years_label(first, last):
    return f"{year_label(first)} to {year_label(last)}"


def year_ranges(starts):
    """First days of years, as words: '1997 to 1998, 2004' or '2016-17 to 2025-26'."""
    groups = []
    for start in sorted(starts):
        if groups and groups[-1][1] == year_after(start, -1):
            groups[-1][1] = start
        else:
            groups.append([start, start])
    return ", ".join(year_label(a) if a == b else years_label(a, b) for a, b in groups)


def missing_years(found, among):
    """The years of ``among`` that are not in ``found``, in words. "" when none is missing."""
    return year_ranges(set(among) - set(found))


# --- Numbers ------------------------------------------------------------------


def cad(value):
    """Whole dollars: finer amounts would suggest precision the totals do not have."""
    return None if value is None else round(value)


def cents(value):
    """Dollars for one of something, such as a trip, where whole dollars would be too coarse."""
    return None if value is None else round(value, 2)


def share(part, whole=1):
    return None if part is None or not whole else round(part / whole, 4)


def iso(day):
    return day.isoformat() if day else None


def dollars(amount):
    """50e6 -> '$50 million', for thresholds written in words."""
    size, word = (1e9, "billion") if abs(amount) >= 999.5e6 else (1e6, "million")
    return f"${amount / size:,.1f}".removesuffix(".0") + f" {word}"


def counted(count, noun):
    """'1 contract' or '2,000 contracts'."""
    return f"{count:,} {noun}{'' if count == 1 else 's'}"


def percent(fraction):
    return f"{fraction:.0%}"


# --- Inflation and population ---------------------------------------------------


class Deflator:
    """Turns nominal dollars into constant dollars per person.

    Prices: Statistics Canada's all-items index for Canada, Ontario and, for the City, the
    Toronto metropolitan area (the smallest place priced). Averaged over the period.
    Population: quarterly estimates for Canada and Ontario averaged over the period; the
    July 1 estimate of the City itself (not the metropolitan area) for Toronto. Where the
    newest estimate is older than the period, it is used for up to 18 months.
    The base year is the newest calendar year with all twelve months of prices.
    """

    def __init__(self, con):
        self.series = {}
        self._means = {}  # the explorer asks for the same few hundred half a million times
        for series, place, day, value in con.execute(
            "SELECT series, geography, period_date, value FROM core.reference_series "
            "WHERE value IS NOT NULL ORDER BY period_date"
        ).fetchall():
            self.series.setdefault((series, place), {})[day] = value
        months = {}
        for day in self.series.get(("cpi", "Canada"), {}):
            months.setdefault(day.year, set()).add(day.month)
        self.base_year = max((year for year, found in months.items() if len(found) == 12), default=None)

    def _mean(self, series, start, end):
        key = (series, start, end)
        if key not in self._means:
            values = [value for day, value in self.series.get(series, {}).items() if start <= day <= end]
            self._means[key] = sum(values) / len(values) if values else None
        return self._means[key]

    def prices(self, level, start, end):
        series = ("cpi", GOVERNMENTS[level].price_place)
        points = self.series.get(series, {})
        # A year the index only starts part-way through has no average.
        if not points or next(iter(points)) > start:
            return None
        return self._mean(series, start, end)

    def people(self, level, start, end):
        series = ("population", GOVERNMENTS[level].people_place)
        points = self.series.get(series, {})
        mean = self._mean(series, start, end)
        if mean:
            return mean
        earlier = [day for day in points if day <= start]
        return points[earlier[-1]] if earlier and (start - earlier[-1]).days <= 550 else None

    def factor(self, level, start, end):
        """Multiply nominal dollars by this to get dollars of the base year."""
        if self.base_year is None:
            return None
        base = self.prices(level, date(self.base_year, 1, 1), date(self.base_year, 12, 31))
        now = self.prices(level, start, end)
        return base / now if base and now else None

    def per_person(self, amount, level, start, end, real=True):
        people = self.people(level, start, end)
        factor = self.factor(level, start, end) if real else 1
        if amount is None or not people or not factor:
            return None
        return round(amount * factor / people, 2)


def real_change(db, level, now, before, start):
    """Change from the year before with inflation taken out, as a fraction. None if it has no meaning."""
    if now is None or not before or before < 0:
        return None
    earlier = year_after(start, -1)
    factor_now = db.deflator.factor(level, start, year_end(start))
    factor_before = db.deflator.factor(level, earlier, year_end(earlier))
    if not factor_now or not factor_before:
        return None
    return round(now * factor_now / (before * factor_before) - 1, 4)


# --- The ranking window for contracts -------------------------------------------


def windows(db):
    """First and last year of the ranking window, for both governments."""
    years = db.contract_years
    result = {}
    if "federal" in years:
        result["last"] = years["federal"]["complete"]
        result["first"] = year_after(result["last"], 1 - WINDOW)
    if "toronto" in years:
        result["last_toronto"] = years["toronto"]["complete"]
        result["first_toronto"] = year_after(result["last_toronto"], 1 - WINDOW)
    # A government that is not loaded yet gets a harmless placeholder for the shared queries.
    for key in ("first", "last", "first_toronto", "last_toronto"):
        result.setdefault(key, date(1900, 1, 1))
    return result


# --- Blocks -------------------------------------------------------------------


def note(title, text, about=None, source=None):
    """A caution. ``about`` is the block it belongs beside; None puts it at the top of the page.

    ``source`` is the (name, address) of the official page it rests on.
    """
    return {"title": title, "text": text, "about": about, **cited(source)}


def cited(source):
    """The page a statement rests on, for a note or a break. Nothing when it needs none."""
    return {"source": {"name": source[0], "url": source[1]}} if source else {}


def named(row, field):
    """A row's name, or null with the reason in words: {"vendor": None, "vendor_missing": "Not filled in"}.

    Reads ``<field>_name_kind``, which the views of setup_named.sql always fill where there is no name.
    """
    kind = row[f"{field}_name_kind"]
    return {field: row[field], **({f"{field}_missing": NAME_KINDS[kind].label} if kind else {})}


def titled(block, headline):
    """The block with its finding as headline. None stays None."""
    return {**block, "headline": headline} if block else None


def basis_block(basis):
    """One of BASES as the site shows it."""
    return {"label": basis.label, "definition": basis.definition}


def whole(amount, period, level=None):
    """What a block's shares are part of, or its per-person figures are worked out from."""
    return {"level": level, "period_label": period, "amount": cad(amount)}


def answer(block, headline=None):
    """A page's opening sentence, with how its figures are counted: that of a block on the page."""
    text = headline or (block or {}).get("headline")
    counted = None
    if text and block:
        bases = [ref["basis"] for ref in block["sources"] if ref["basis"]]
        counted = {
            "bases": [basis for place, basis in enumerate(bases) if basis not in bases[:place]],
            "wholes": block.get("wholes", []),
        }
    return {"answer": text or None, "answer_counted": counted if counted and counted["bases"] else None}


def stat(key, label, value, unit, period, source, prior=None, prior_label=None, wholes=()):
    if value is None:
        prior = None
    return {
        "key": key,
        "label": label,
        "value": value,
        "unit": unit,
        "period_label": period,
        "prior_value": prior,
        "prior_label": prior_label if prior is not None else None,
        "source": source,
        "wholes": list(wholes),
    }


def table(rows, sources, total=None):
    """A table block, or None when there are no rows."""
    return {"rows": rows, "total_rows": total or len(rows), "sources": sources} if rows else None


def ranked(rows, unit, period, sources, apart=None, not_named=()):
    """Bars. ``apart`` is one bar() that is not part of the comparison, such as "Number not stated".

    ``not_named`` is what goes to no name, by the reason (see unnamed_bars). The site lists it beside the
    bars and not among them, where one such amount could be longer than any name's.
    """
    if not rows:
        return None
    return {
        "headline": None,
        "unit": unit,
        "period_label": period,
        "apart": apart,
        **({"not_named": list(not_named)} if not_named else {}),
        "rows": rows,
        "sources": sources,
    }


def unnamed_bars(rows, noun):
    """What the publisher names nobody for, by the reason, from rows of (kind, records, value)."""
    found = {row["kind"]: row for row in rows if row["value"] > 0}
    return [
        bar(kind.label, cad(found[key]["value"]), None, counted(found[key]["records"], noun))
        for key, kind in NAME_KINDS.items()
        if key in found
    ]


def bar(label, value, level=None, remark=None):
    return {"label": label, "value": value, "level": level, "note": remark}


def period_words(start, grain):
    """First day of a period -> 'September 2026', 'January to March 2026', '2025-26' or '2025'."""
    if grain == "month":
        return f"{start:%B} {start.year}"
    if grain == "quarter":
        return f"{start:%B} to {start.replace(month=start.month + 2):%B} {start.year}"
    return year_label(start)


def period_end(start, grain):
    months = {"month": 1, "quarter": 3, "year": 12}[grain]
    index = start.month - 1 + months
    return date(start.year + index // 12, index % 12 + 1, 1) - timedelta(days=1)


def all_starts(found, grain):
    """Every period from the first to the last, so that missing ones show as gaps."""
    starts, current = [], min(found)
    while current <= max(found):
        starts.append(current)
        current = period_end(current, grain) + timedelta(days=1)
    return starts


def line_series(key, label, values, grain, convert=cad):
    """One nominal series from {start: value}, with nulls for missing periods."""
    return {
        "key": key,
        "label": label,
        "points": [[iso(day), convert(values.get(day))] for day in all_starts(values, grain)],
    }


def breaks_of(source, sector=None, level=None):
    """config.BREAKS that touch a line drawn from a source: one sector's, or a total. ``level`` is for a
    source that covers several governments."""
    return [
        found
        for found in BREAKS.get(source, ())
        if (sector is None or found.sectors is None or sector in found.sectors)
        and (level is None or found.level is None or found.level == level)
    ]


def period_notes(db, source, about=None, level=None):
    """config.PERIOD_NOTES of a source as cautions beside the block ``about``."""
    return [
        note(found.label, db.fill(found.text), about, found.source)
        for found in PERIOD_NOTES.get(source, ())
        if level is None or found.level in (None, level)
    ]


def breaks(source, series_key=None, sector=None):
    """Events that cut a line where its source changed what it counts.

    ``series_key`` limits the cut to one line of a chart that mixes sources or sectors.
    """
    events = [
        {
            "date": iso(found.day),
            "label": found.label,
            "text": found.text,
            "kind": "break",
            **cited(found.source),
        }
        for found in breaks_of(source, sector)
    ]
    return [{**event, "series_key": series_key} for event in events] if series_key else events


def compared_stat(key, label, unit, values, ref, period=year_label, convert=cad, wholes=None):
    """The newest of {year start: value} as a headline number, beside the year before.

    ``ref`` makes the source from the last day of that year, and ``wholes`` what the number is
    part of or worked out from, from its first.
    """
    if not values:
        return []
    now = max(values)
    before = year_after(now, -1)
    return [
        stat(
            key,
            label,
            convert(values[now]),
            unit,
            period(now),
            ref(year_end(now)),
            convert(values[before]) if values.get(before) is not None else None,
            year_label(before),
            wholes(now) if wholes else (),
        )
    ]


def time_series(
    lines,
    grain,
    unit,
    sources,
    db=None,
    events=(),
    incomplete_before=None,
    incomplete_series=None,
    partial_after=None,
    partial_label="Not finished",
):
    """A line chart block.

    ``lines`` is a list of (key, label, level, {period start: value}). With ``db`` the
    real per-person version is added, using each line's own level. ``incomplete_series`` is
    the key of the one line whose records are incomplete, where the others' are not.
    """
    lines = [line for line in lines if any(value is not None for value in line[3].values())]
    if not lines:
        return None
    convert = {"cad": cad, "cad_each": cents, "minutes": cents, "percent": share}.get(
        unit, lambda value: value
    )
    nominal = [line_series(key, label, values, grain, convert) for key, label, _, values in lines]
    real, base = None, None
    if db is not None and db.deflator.base_year:
        base = db.deflator.base_year
        real = [
            {
                "key": key,
                "label": label,
                "points": [
                    [iso(day), db.deflator.per_person(values.get(day), level, day, period_end(day, grain))]
                    for day in all_starts(values, grain)
                ],
            }
            for key, label, level, values in lines
        ]
    return {
        "headline": None,
        "grain": grain,
        "unit": unit,
        "nominal": nominal,
        "real_per_capita": real,
        "real_base_year": base,
        "events": list(events),
        "incomplete_before": iso(incomplete_before),
        **({"incomplete_series": incomplete_series} if incomplete_before and incomplete_series else {}),
        "partial_after": iso(partial_after),
        "partial_label": partial_label if partial_after else None,
        "sources": sources,
    }


def stacked(lines, grain, sources, unit="cad", events=()):
    """A parts-of-a-whole block from (key, label, {start: value}); all lines share dates.

    What the newest period's shares are part of is worked out here, as the site states it.
    """
    days = sorted({day for _, _, values in lines for day in values})
    if not days:
        return None
    convert = cents if unit == "cad_each" else cad
    series = [
        {
            "key": key,
            "label": label,
            "points": [[iso(day), max(0, convert(values.get(day) or 0))] for day in days],
        }
        for key, label, values in lines
    ]
    newest = period_words(days[-1], grain)
    return {
        "headline": None,
        "grain": grain,
        "unit": unit,
        "sources": sources,
        "events": list(events),
        "wholes": [whole(sum(line["points"][-1][1] for line in series), newest)] if unit == "cad" else [],
        "series": series,
    }
