"""overview.json"""

from export import counts
from export import headlines as say
from export.common import (
    answer,
    bar,
    cad,
    note,
    period_end,
    ranked,
    share,
    time_series,
    titled,
    whole,
    year_end,
    year_label,
)
from export.config import FINAL_ACCOUNTS, GOVERNMENTS, LEVEL_LABEL, LEVELS
from export.counts import all_result_changes, explain, result_difference, sector_years, totals
from export.pages import finance_sections as finances
from export.pages import spending as sp

# Whose spending each block is about, for the notes on why its totals differ from the headline's.
ABOUT = {"per_hundred": LEVELS, "spending_by_level": LEVELS, "money_flow": ("ontario",)}


def overview(db):
    months = sp.monthly(db)
    by_sector = sector_years(db)
    hundred = per_hundred(db, by_sector)
    accounts, net_debt = finances.together(db)
    page = {
        **answer(hundred),
        "stats": stats(db),
        "per_hundred": hundred,
        "federal_balance": federal_balance(db, months),
        "federal_monthly": federal_monthly(db, months),
        "spending_by_level": spending_by_level(db, by_sector),
        "all_governments": all_governments(db),
        "all_governments_accounts": accounts,
        "all_governments_debt": net_debt,
        "money_flow": money_flow(db, by_sector),
    }
    results = page["federal_balance"] and result_difference(db, "federal", "federal_balance", "federal_costs")
    return {
        **page,
        "differences": explain(db, page, ABOUT, by_purpose={"per_hundred"}) + ([results] if results else []),
        "notes": NOTES,
    }


NOTES = [
    note(
        "Do not add the three governments together",
        "Money the federal government sends to Ontario is federal spending, then Ontario spending when the "
        "province uses it. Adding them would count it twice.",
    ),
    note(
        "Per $100 spent, not of your taxes",
        "Spending is also paid for by borrowing and by transfers from other governments. For Canada and Ontario, transport is "
        "inside “Economy and jobs”; for Toronto it is on its own.",
        "per_hundred",
    ),
    note(
        "Two totals from Statistics Canada",
        "This is another table than the one by purpose. It counts the yearly wear on buildings and equipment as a cost, so its total is "
        "higher. Both leave out the Canada and Quebec Pension Plans, and the two are never mixed here.",
        "all_governments_accounts",
    ),
]


def stats(db):
    """One total per government first, because phones show the first three."""
    spending = [
        item
        for level, government in GOVERNMENTS.items()
        for item in sp.total_stat(db, level, f"{level}_spending", f"{government.name} spending")
    ]
    return [
        *spending,
        *sp.per_person_stat(
            db, "federal", "federal_per_person", "Federal spending per person, after inflation"
        ),
        *sp.debt_stat(db, "federal", "federal_debt_charges", "Federal interest on debt"),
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
    wholes = [whole(panel["total"], panel["period_label"], panel["level"]) for panel in panels]
    block = {"headline": None, "panels": panels, "wholes": wholes, "sources": sources}
    return titled(block, say.hundred(block))


def federal_balance(db, months):
    """Revenue minus spending per fiscal year, with the year still running marked as partial.

    The newest months are only in the monthly accounts, so every column is from them. What the final accounts say was
    spent, and their result, are beside each year that has them.
    """
    years = sp.by_fiscal_year(months)
    final = {start: after for start, (_, after, _) in db.once(all_result_changes)["federal"].items()}
    spent = totals(db, FINAL_ACCOUNTS, "federal")
    rows = []
    for start, found in years.items():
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
                "final_spending": cad(spent[start]) if start in final else None,
                "final_balance": cad(final.get(start)),
                "partial_label": partial,
            }
        )
    if not rows:
        return None
    through = period_end(max(row["period_start"] for row in months), "month")
    sources = [db.ref(sp.MONTHLY, through)]
    if final:
        sources.append(db.ref(finances.ACCOUNTS, year_end(max(final))))
    block = {"headline": None, "rows": rows, "sources": sources}
    return titled(block, say.balance(block))


def federal_monthly(db, months):
    if not months:
        return None
    expenses = {row["period_start"]: row["expenses"] for row in months}
    revenue = {row["period_start"]: row["revenue"] for row in months}
    source = db.ref(sp.MONTHLY, extra=sp.real_caveat(db, "federal"))
    block = time_series(
        [("expenses", "Spending", "federal", expenses), ("revenue", "Revenue", "federal", revenue)],
        "month",
        "cad",
        [source],
        db,
    )
    return titled(block, say.monthly_balance(block))


def spending_by_level(db, by_sector):
    levels = [level for level in LEVELS if level in by_sector]
    block = time_series(
        [
            (level, LEVEL_LABEL[level], level, totals(db, GOVERNMENTS[level].sectors_by, level))
            for level in levels
        ],
        "year",
        "cad",
        sp.sector_sources(db, levels, by_sector),
        db,
        [event for level in levels for event in sp.sector_breaks(level, series_key=level)],
    )
    return titled(block, say.levels_trend(block))


def all_governments(db):
    """The one total that adds governments together without counting a dollar twice."""
    rows = counts.all_governments(db)
    if not rows:
        return None
    start = rows[0]["year_start"]

    def each(amount):
        person = db.deflator.per_person(amount, "federal", start, year_end(start), real=False)
        return f"{say.money(round(person))} per person" if person else None

    block = ranked(
        [bar(row["sector"], cad(row["amount"]), None, each(row["amount"])) for row in rows],
        "cad",
        year_label(start),
        [db.ref("reference.cofog_consolidated", year_end(start))],
    )
    total = sum(row["amount"] for row in rows)
    block["wholes"] = [whole(total, year_label(start))]
    return titled(block, say.together(block, total))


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
            db.ref(
                "reference.provincial_finance",
                year_end(start),
                "Transfers are grants from all other governments, nearly all of them federal.",
            ),
            *sp.sector_sources(db, ["ontario"], by_sector, real=False),
        ],
        "wholes": [whole(totals(db, "purpose", "ontario")[start], year_label(start), "ontario")],
    }
    return titled(block, say.flow(block))
