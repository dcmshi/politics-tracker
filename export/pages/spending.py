"""Spending figures used by the overview, the three government pages and the sector page."""

from export.common import source_ref

FUNCTION = "reference.cofog_component"
CITY = "toronto.operating_budget"
MONTHLY = "federal.fiscal_monitor"
QUARTERLY = "ontario.fao_spending"
CITY_ACTUAL = "legislatures.fir_toronto"
STATEMENTS = "ontario.ministry_statements"
HOUSING_SECTOR = "Social services and housing"

# The source each page uses for organizations and programs. Sources repeat each other's
# dollars, so exactly one is used at a time. If the preferred one is not loaded, the one
# naming the most organizations is used instead.
ORGANIZATION_SOURCES = {"federal": "federal.infobase_org", "ontario": QUARTERLY, "toronto": CITY}
PROGRAM_SOURCES = {"federal": "federal.infobase_program", "ontario": QUARTERLY, "toronto": CITY}
# Not a whole government: capital only, police only, or a different cut of the same money.
# The City's yearly accounts are complete but count differently from its budget, so they are
# only ever read by the annual-accounts and sector queries, which name them.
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
    """Federal months: list of rows with expenses, debt_charges and revenue."""
    return db.rows("federal_monthly")


def fiscal_year_start(day):
    return day.replace(year=day.year if day.month >= 4 else day.year - 1, month=4, day=1)


def monthly_years(rows):
    """Complete federal fiscal years: {April 1: totals}."""
    years = {}
    for row in rows:
        total = years.setdefault(
            fiscal_year_start(row["period_start"]),
            {"months": 0, "expenses": 0, "revenue": 0, "debt_charges": 0},
        )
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

    Federal and Ontario: StatCan by function. Toronto: the actual spending it reports to the
    province, without depreciation and with interest split out, which is how StatCan counts.
    """
    result = {}
    for row in db.rows("function_spending"):
        result.setdefault(row["level"], {}).setdefault(row["sector"], {})[row["year_start"]] = row["amount"]
    for row in db.rows("toronto_actual_sectors"):
        result.setdefault("toronto", {}).setdefault(row["sector"], {})[row["year_start"]] = row["amount"]
    return result


def chart_years(db, level, sector, years):
    """A sector's years for a line chart: Toronto's public housing is taken out.

    Its accounting changed in 2013 and again around 2023, so a line that included it would
    show falls and jumps that never happened. Tables and totals keep it.
    """
    if level != "toronto" or sector != HOUSING_SECTOR:
        return years
    housing = {
        row["year_start"]: row["public_housing"]
        for row in db.rows("toronto_actual_sectors")
        if row["sector"] == sector
    }
    return {start: amount - housing.get(start, 0) for start, amount in years.items()}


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


def sector_sources(db, levels, by_sector, real=True, housing=None):
    """Footers for sector charts; ``real`` adds how the per-person view is made.

    housing: what to say about Toronto's public housing: 'line' (left out), 'total' or None.
    """
    refs = []
    method = real_caveat(db, *levels) if real else ""
    national = [level for level in levels if level != "toronto" and level in by_sector]
    if national:
        newest = max(max(years) for level in national for years in by_sector[level].values())
        refs.append(
            source_ref(
                FUNCTION,
                newest.replace(year=newest.year + 1, month=3, day=31),
                f"{source_caveat(FUNCTION)} {method}".strip(),
            )
        )
    if "toronto" in levels and "toronto" in by_sector:
        newest = max(max(years) for years in by_sector["toronto"].values())
        extra = "" if national else method
        words = {
            "line": "Public housing is left out of this chart because the way it is counted changed in 2013 and again around 2023.",
            "total": "The way public housing is counted changed in 2013, which lowers later years by a few percent.",
        }.get(housing, "")
        text = (
            "Actual spending by the City and its agencies, as reported to the province. Leaves out depreciation and shows interest "
            "as debt charges, to match Statistics Canada's method."
        )
        refs.append(
            source_ref(
                CITY_ACTUAL, newest.replace(month=12, day=31), " ".join(filter(None, [text, words, extra]))
            )
        )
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
    source = (
        preferred if preferred in usable else max(usable, key=lambda s: (usable[s][-1]["organizations"], s))
    )
    years = usable[source]
    # Department plans reach past the present, so prefer the newest year with actual
    # spending. The City only publishes budgets: take its newest one, not its 2010 actuals.
    done = [row for row in years if row["is_complete"] and row["actual"] and row["budget"]]
    return source, (years if level == "toronto" and not need_actual else done or years)[-1], years


def accounts(db, source):
    """One source of yearly accounts: [{year_start, spending, revenue}]."""
    return db.rows("annual_accounts_totals", {"source": source})
