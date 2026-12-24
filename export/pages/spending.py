"""Spending figures used by the overview, the three government pages and the sector page."""

from export.common import LEVEL_LABEL, source_ref

FUNCTION = "reference.cofog_component"
CITY = "toronto.operating_budget"
MONTHLY = "federal.fiscal_monitor"
QUARTERLY = "ontario.fao_spending"
CITY_LABEL = "Toronto (approved budget)"

# The source each page uses for organizations and programs. Sources repeat each other's
# dollars, so exactly one is used at a time. If the preferred one is not loaded, the one
# naming the most organizations is used instead.
ORGANIZATION_SOURCES = {"federal": "federal.infobase_org", "ontario": QUARTERLY, "toronto": CITY}
PROGRAM_SOURCES = {"federal": "federal.infobase_program", "ontario": QUARTERLY, "toronto": CITY}
# Not a whole government: capital only, police only, or a different cut of the same money.
PARTIAL_SOURCES = {"toronto.capital_budget", "toronto.police_budget", "federal.infobase_object"}


def real_caveat(db, *levels):
    """How the per-person view is made, in words."""
    if not db.deflator.base_year:
        return ""
    place = " Toronto uses the metropolitan area's price index and the City's own population." if "toronto" in levels else ""
    return (f"Per-person figures are in {db.deflator.base_year} dollars, using Statistics Canada's "
            f"consumer price index and population estimates.{place}")


def monthly(db):
    """Federal months: list of rows with expenses, debt_charges and revenue."""
    return db.rows("federal_monthly")


def fiscal_year_start(day):
    return day.replace(year=day.year if day.month >= 4 else day.year - 1, month=4, day=1)


def monthly_years(rows):
    """Complete federal fiscal years: {April 1: totals}."""
    years = {}
    for row in rows:
        total = years.setdefault(fiscal_year_start(row["period_start"]),
                                 {"months": 0, "expenses": 0, "revenue": 0, "debt_charges": 0})
        total["months"] += 1
        for key in ("expenses", "revenue", "debt_charges"):
            total[key] += row[key] or 0
    return {start: total for start, total in years.items() if total["months"] == 12}


def quarterly(db):
    """Ontario quarters: {first day: dollars}."""
    return {row["period_start"]: row["amount"] for row in db.rows("ontario_quarters")}


def quarterly_years(quarters):
    years = {}
    for day, amount in quarters.items():
        years.setdefault(fiscal_year_start(day), []).append(amount)
    return {start: sum(amounts) for start, amounts in years.items() if len(amounts) == 4}


def sector_years(db):
    """Spending by level, sector and year: {level: {sector name: {start: dollars}}}.

    Federal and Ontario: StatCan by function. Toronto: approved operating budget.
    """
    result = {}
    for row in db.rows("function_spending"):
        result.setdefault(row["level"], {}).setdefault(row["sector"], {})[row["year_start"]] = row["amount"]
    db.setup("spending_by_year")
    for row in db.rows("year_sector_totals", {"source": CITY}):
        if row["budget"] is not None:  # 2008 and 2009 have actuals only
            result.setdefault("toronto", {}).setdefault(row["sector"], {})[row["year_start"]] = row["budget"]
    return result


def level_totals(by_sector):
    """{level: {start: dollars}} from sector_years()."""
    totals = {}
    for level, sectors in by_sector.items():
        for years in sectors.values():
            for start, amount in years.items():
                totals.setdefault(level, {}).setdefault(start, 0)
                totals[level][start] += amount
    return totals


def source_caveat(source):
    return source_ref(source)["caveat"] or ""


def sector_sources(db, levels, by_sector, real=True):
    """Footers for sector charts; ``real`` adds how the per-person view is made."""
    refs = []
    method = real_caveat(db, *levels) if real else ""
    national = [level for level in levels if level != "toronto" and level in by_sector]
    if national:
        newest = max(max(years) for level in national for years in by_sector[level].values())
        refs.append(source_ref(FUNCTION, newest.replace(year=newest.year + 1, month=3, day=31),
                               f"{source_caveat(FUNCTION)} {method}".strip()))
    if "toronto" in levels and "toronto" in by_sector:
        newest = max(max(years) for years in by_sector["toronto"].values())
        extra = "" if national else method
        refs.append(source_ref(CITY, newest.replace(month=12, day=31),
                               f"{source_caveat(CITY)} Divisions are sorted into sectors by this site. {extra}".strip()))
    return refs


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
    source = preferred if preferred in usable else max(usable, key=lambda s: (usable[s][-1]["organizations"], s))
    years = usable[source]
    # Department plans reach past the present, so prefer the newest year with actual
    # spending. The City only publishes budgets: take its newest one, not its 2010 actuals.
    done = [row for row in years if row["is_complete"] and row["actual"] and row["budget"]]
    return source, (years if level == "toronto" and not need_actual else done or years)[-1], years


def label(level):
    return CITY_LABEL if level == "toronto" else LEVEL_LABEL[level]
