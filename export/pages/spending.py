"""Spending figures used by the overview, the three government pages and the sector page."""

from export.common import breaks, compared_stat, whole, year_end, year_label
from export.config import GOVERNMENTS
from export.counts import DEBT, counts, headline_totals, way_ref
from export.sources import BASES

CITY = "toronto.operating_budget"
MONTHLY = "federal.fiscal_monitor"
QUARTERLY = "ontario.fao_spending"
CITY_ACTUAL = "legislatures.fir_toronto"
# A sector smaller than this in every year is a few stray dollars, not worth a line or a bar.
MIN_SECTOR = 1e6

# Not a whole government: capital only, police only, or a different cut of the same money.
# The City's yearly accounts are complete but count differently from its budget, so they are
# only ever read as ways of counting (export/counts.py), which name them.
PARTIAL_SOURCES = {"toronto.capital_budget", "toronto.police_budget", "federal.infobase_object", CITY_ACTUAL}


def real_caveat(db, *levels):
    """How the per-person view is made, in words."""
    if not db.deflator.base_year:
        return ""
    place = (
        " Toronto uses the metropolitan area's price index and the City's own population."
        if "toronto" in levels
        else ""
    )
    return (
        f"Per-person figures are in {db.deflator.base_year} dollars, using Statistics Canada's "
        f"consumer price index and population estimates.{place}"
    )


def monthly(db):
    """Federal months: list of rows with expenses and revenue."""
    return db.rows("federal_monthly")


def fiscal_year_start(day):
    return day.replace(year=day.year if day.month >= 4 else day.year - 1, month=4, day=1)


def by_fiscal_year(months):
    """Federal months grouped by fiscal year: {April 1: its rows, oldest first}."""
    years = {}
    for row in months:
        years.setdefault(fiscal_year_start(row["period_start"]), []).append(row)
    return dict(sorted(years.items()))


def quarterly(db):
    """Ontario quarters: {first day: dollars}."""
    return {row["period_start"]: row["amount"] for row in db.rows("ontario_quarters")}


# --- Headline numbers --------------------------------------------------------------


def headline_ref(db, level):
    """What compared_stat() needs to name the source of a government's headline total."""
    return lambda end: way_ref(db, GOVERNMENTS[level].ways[0], end)


def headline_whole(level, years):
    """The same for what a share or a per-person figure is worked out from."""
    return lambda start: [whole(years[start], year_label(start), level)]


def total_stat(db, level, key="spending", label="Total spending"):
    """Total spending in the newest complete year. Nothing when no year is loaded."""
    return compared_stat(key, label, "cad", headline_totals(db, level), headline_ref(db, level))


def per_person_stat(db, level, key="per_person", label="Spending per person, after inflation"):
    years = headline_totals(db, level)
    real = {
        start: db.deflator.per_person(amount, level, start, year_end(start))
        for start, amount in years.items()
    }
    return compared_stat(
        key,
        label,
        "cad",
        real,
        headline_ref(db, level),
        lambda start: f"{year_label(start)}, in {db.deflator.base_year} dollars",
        wholes=headline_whole(level, years),
    )


def debt_stat(db, level, key="debt_charges", label="Interest on debt"):
    found = db.once(counts).get((GOVERNMENTS[level].ways[0], level), {})
    years = {start: sectors[DEBT] for start, sectors in found.items() if DEBT in sectors}
    return compared_stat(
        key,
        label,
        "cad",
        years,
        headline_ref(db, level),
        wholes=headline_whole(level, headline_totals(db, level)),
    )


# --- Sectors -----------------------------------------------------------------------


def sector_lines(db, level, by_sector):
    """One line per sector worth showing, for time_series()."""
    return [
        (db.sectors[name], name, level, years)
        for name, years in by_sector.get(level, {}).items()
        if any(abs(amount) >= MIN_SECTOR for amount in years.values())
    ]


def sector_sources(db, levels, by_sector, real=True):
    """Footers for charts by purpose; ``real`` adds how the per-person view is made."""
    refs = {}
    for level in levels:
        if level in by_sector:
            newest = max(max(years) for years in by_sector[level].values())
            basis = GOVERNMENTS[level].sectors_by
            refs[basis] = max(newest, refs.get(basis, newest))
    method = real_caveat(db, *levels) if real else ""
    return [
        way_ref(db, basis, year_end(newest), method if place == 0 else "")
        for place, (basis, newest) in enumerate(refs.items())
    ]


def sector_breaks(level, sector=None, series_key=None):
    """Where the lines of a chart by purpose are cut: one sector's, or a government's total."""
    return breaks(BASES[GOVERNMENTS[level].sectors_by].source, series_key, sector)


# --- Budgets -----------------------------------------------------------------------


def pick_source(db, level, preferred, need_actual):
    """(source, newest usable year row, all its years) or None.

    need_actual: the year must have both a budget and complete actual spending.
    """
    db.setup("spending_by_year")
    usable = {}
    for row in db.rows("source_years"):
        if row["level"] != level or row["source"] in PARTIAL_SOURCES:
            continue
        if need_actual and not (row["is_complete"] and row["actual"] and row["budget"]):
            continue
        usable.setdefault(row["source"], []).append(row)
    if not usable:
        return None
    source = (
        preferred if preferred in usable else max(usable, key=lambda s: (usable[s][-1]["organizations"], s))
    )
    years = usable[source]
    # Department plans reach past the present, so prefer the newest year with actual
    # spending. The City only publishes budgets: take its newest one, not its 2010 actuals.
    done = [row for row in years if row["is_complete"] and row["actual"] and row["budget"]]
    return source, (years if level == "toronto" and not need_actual else done or years)[-1], years
