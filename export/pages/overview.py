"""overview.json"""

from export import headlines as say
from export.common import (
    breaks,
    cad,
    note,
    period_end,
    share,
    source_ref,
    time_series,
    titled,
    year_end,
    year_label,
)
from export.config import GOVERNMENTS, LEVEL_LABEL, LEVELS
from export.pages import spending as sp


def overview(db):
    months = sp.monthly(db)
    by_sector = sp.sector_years(db)
    hundred = per_hundred(db, by_sector)
    return {
        "answer": hundred["headline"] if hundred else None,
        "stats": stats(db),
        "per_hundred": hundred,
        "federal_balance": federal_balance(months),
        "federal_monthly": federal_monthly(db, months),
        "spending_by_level": spending_by_level(db, by_sector),
        "money_flow": money_flow(db, by_sector),
        "notes": [
            note(
                "Do not add the three governments together",
                "Money the federal government sends to Ontario is federal spending, then Ontario spending when the "
                "province uses it. Adding them would count it twice.",
            ),
            note(
                "Each government is counted as it reports",
                "The headline Toronto figure includes depreciation, as the City's accounts do. The yearly comparison leaves it out for "
                "all three governments.",
                "spending_by_level",
            ),
            note(
                "The monthly and yearly federal totals differ",
                "The monthly series is the Fiscal Monitor's unaudited total. The yearly comparison uses Statistics "
                "Canada's spending-by-function table, which follows international accounting rules.",
                "federal_monthly",
            ),
            note(
                "Per $100 spent, not of your taxes",
                "Spending is also paid for by borrowing and by transfers from other governments. For Canada and Ontario, transport is "
                "inside “Economy and jobs”, because the source does not show it separately; Toronto reports it on its own line.",
                "per_hundred",
            ),
        ],
    }


def stats(db):
    """One total per government first, because phones show the first three."""
    totals = [
        item
        for level, government in GOVERNMENTS.items()
        for item in sp.total_stat(db, level, f"{level}_spending", f"{government.name} spending")
    ]
    return [
        *totals,
        *sp.per_person_stat(
            db, "federal", "federal_per_person", "Federal spending per person, after inflation"
        ),
        *sp.debt_stat(db, "federal_debt_charges", "Federal interest on debt"),
    ]


def per_hundred(db, by_sector):
    """The newest year of each government's spending by sector, as parts of $100."""
    panels = []
    for level in LEVELS:
        sectors = by_sector.get(level, {})
        newest = max((start for years in sectors.values() for start in years), default=None)
        if not newest:
            continue
        # Amounts under a million are rounding or a few stray dollars, as on the sector page.
        amounts = {name: years.get(newest) or 0 for name, years in sectors.items()}
        amounts = {name: amount for name, amount in amounts.items() if amount >= sp.MIN_SECTOR}
        total = sum(amounts.values())
        if not total:
            continue
        panels.append(
            {
                "level": level,
                "period_label": year_label(newest),
                "total": cad(total),
                "rows": [
                    {
                        "sector": db.sectors[name],
                        "label": name,
                        "value": share(amount, total),
                        "amount": cad(amount),
                    }
                    for name, amount in sorted(amounts.items(), key=lambda item: (-item[1], item[0]))
                ],
            }
        )
    if not panels:
        return None
    sources = sp.sector_sources(db, [panel["level"] for panel in panels], by_sector, real=False)
    block = {"headline": None, "panels": panels, "sources": sources}
    return titled(block, say.hundred(block))


def federal_balance(months):
    """Revenue minus spending per fiscal year, with the year still running marked as partial."""
    years = {}
    for row in months:
        years.setdefault(sp.fiscal_year_start(row["period_start"]), []).append(row)
    rows = []
    for start, found in sorted(years.items()):
        if any(row["expenses"] is None or row["revenue"] is None for row in found):
            continue
        partial = None
        if len(found) < 12:
            if start != max(years):
                continue  # the series starts part-way through its first year
            partial = f"April to {found[-1]['period_start']:%B} only"
        revenue = cad(sum(row["revenue"] for row in found))
        spending = cad(sum(row["expenses"] for row in found))
        rows.append(
            {
                "fiscal_year": year_label(start),
                "revenue": revenue,
                "spending": spending,
                "balance": revenue - spending,
                "partial_label": partial,
            }
        )
    if not rows:
        return None
    through = period_end(max(row["period_start"] for row in months), "month")
    block = {"headline": None, "rows": rows, "sources": [source_ref(sp.MONTHLY, through)]}
    return titled(block, say.balance(block))


def federal_monthly(db, months):
    if not months:
        return None
    expenses = {row["period_start"]: row["expenses"] for row in months}
    revenue = {row["period_start"]: row["revenue"] for row in months}
    source = source_ref(
        sp.MONTHLY, db.newest(sp.MONTHLY), f"{sp.source_caveat(sp.MONTHLY)} {sp.real_caveat(db, 'federal')}"
    )
    block = time_series(
        [("expenses", "Spending", "federal", expenses), ("revenue", "Revenue", "federal", revenue)],
        "month",
        "cad",
        [source],
        db,
    )
    return titled(block, say.monthly_balance(block))


def spending_by_level(db, by_sector):
    totals = sp.level_totals(by_sector)
    levels = [level for level in LEVELS if level in totals]
    block = time_series(
        [(level, LEVEL_LABEL[level], level, totals[level]) for level in levels],
        "year",
        "cad",
        sp.sector_sources(db, levels, by_sector, housing="total"),
        db,
        breaks(sp.CITY_ACTUAL, "toronto"),
    )
    return titled(block, say.levels_trend(block))


def money_flow(db, by_sector):
    """Ontario's money in and out for the newest year with both sides.

    Only this link can be drawn without double counting: the federal by-function figures
    already contain the transfers, and do not say which sector they belong to. Toronto is
    left out because its provincial and federal grants are inside Ontario's and Canada's
    sector amounts too.
    """
    if "ontario" not in by_sector or not db.has("raw.statcan_provincial_finance"):
        return None
    funding = {row["ref_year"]: row for row in db.rows("ontario_funding")}
    years = {start for sector in by_sector["ontario"].values() for start in sector if start.year in funding}
    if not years:
        return None
    start = max(years)
    money = funding[start.year]
    if None in (money["revenue"], money["grants"], money["balance"]):
        return None
    nodes = [
        {"id": "federal", "label": "Federal transfers", "level": "federal", "sector": None},
        {"id": "own", "label": "Ontario’s taxes and other revenue", "level": None, "sector": None},
        {"id": "ontario", "label": "Ontario", "level": "ontario", "sector": None},
    ]
    links = [
        {"source": "federal", "target": "ontario", "value": cad(money["grants"])},
        {"source": "own", "target": "ontario", "value": cad(money["revenue"] - money["grants"])},
    ]
    if money["balance"] < 0:
        nodes.insert(2, {"id": "gap", "label": "Borrowing and savings", "level": None, "sector": None})
        links.append({"source": "gap", "target": "ontario", "value": cad(-money["balance"])})
    amounts = sorted(
        ((found.get(start) or 0, name) for name, found in by_sector["ontario"].items()), reverse=True
    )
    for amount, name in amounts:
        if amount >= 1e6:
            nodes.append({"id": db.sectors[name], "label": name, "level": None, "sector": db.sectors[name]})
            links.append({"source": "ontario", "target": db.sectors[name], "value": cad(amount)})
    block = {
        "headline": None,
        "fiscal_year": year_label(start),
        "nodes": nodes,
        "links": links,
        "sources": [
            source_ref(
                "reference.provincial_finance",
                year_end(start),
                "Transfers are grants from all other governments, nearly all of them federal. Leaves out depreciation.",
            ),
            source_ref(sp.FUNCTION, year_end(start)),
        ],
    }
    return titled(block, say.flow(block))
