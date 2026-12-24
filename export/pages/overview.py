"""overview.json"""

from export.common import (
    LEVEL_LABEL,
    cad,
    note,
    source_ref,
    stat,
    time_series,
    year_after,
    year_end,
    year_label,
)
from export.pages import spending as sp


def overview(db):
    months = sp.monthly(db)
    by_sector = sp.sector_years(db)
    return {
        "stats": stats(db, months, by_sector),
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
            ),
            note(
                "The monthly and yearly federal totals differ",
                "The monthly series is the Fiscal Monitor's unaudited total. The yearly comparison uses Statistics "
                "Canada's spending-by-function table, which follows international accounting rules.",
            ),
        ],
    }


def stats(db, months, by_sector):
    result = []
    years = sp.monthly_years(months)
    if years:
        now = max(years)
        before = year_after(now, -1)
        source = source_ref(sp.MONTHLY, year_end(now))
        old = years.get(before, {})

        def per_person(start):
            return cad(
                db.deflator.per_person(
                    years.get(start, {}).get("expenses"), "federal", start, year_end(start)
                )
            )

        result += [
            stat(
                "federal_spending",
                "Federal spending",
                cad(years[now]["expenses"]),
                "cad",
                year_label(now),
                source,
                cad(old.get("expenses")),
                year_label(before),
            ),
            stat(
                "federal_per_person",
                "Federal spending per person, after inflation",
                per_person(now),
                "cad",
                f"{year_label(now)}, in {db.deflator.base_year} dollars",
                source,
                per_person(before),
                year_label(before),
            ),
            stat(
                "federal_debt_charges",
                "Federal interest on debt",
                cad(years[now]["debt_charges"]),
                "cad",
                year_label(now),
                source,
                cad(old.get("debt_charges")),
                year_label(before),
            ),
        ]
    ontario = sp.quarterly_years(sp.quarterly(db))
    if ontario:
        now = max(ontario)
        before = year_after(now, -1)
        result.append(
            stat(
                "ontario_spending",
                "Ontario spending",
                cad(ontario[now]),
                "cad",
                year_label(now),
                source_ref(sp.QUARTERLY, year_end(now)),
                cad(ontario.get(before)),
                year_label(before),
            )
        )
    city = {row["year_start"]: row["spending"] for row in sp.accounts(db, sp.CITY_ACTUAL)}
    if city:
        now = max(city)
        before = year_after(now, -1)
        result.append(
            stat(
                "toronto_spending",
                "City of Toronto spending",
                cad(city[now]),
                "cad",
                year_label(now),
                source_ref(sp.CITY_ACTUAL, year_end(now)),
                cad(city.get(before)),
                year_label(before),
            )
        )
    return result


def federal_monthly(db, months):
    if not months:
        return None
    expenses = {row["period_start"]: row["expenses"] for row in months}
    revenue = {row["period_start"]: row["revenue"] for row in months}
    source = source_ref(
        sp.MONTHLY, db.newest(sp.MONTHLY), f"{sp.source_caveat(sp.MONTHLY)} {sp.real_caveat(db, 'federal')}"
    )
    return time_series(
        [("expenses", "Spending", "federal", expenses), ("revenue", "Revenue", "federal", revenue)],
        "month",
        "cad",
        [source],
        db,
    )


def spending_by_level(db, by_sector):
    totals = sp.level_totals(by_sector)
    levels = [level for level in ("federal", "ontario", "toronto") if level in totals]
    return time_series(
        [(level, LEVEL_LABEL[level], level, totals[level]) for level in levels],
        "year",
        "cad",
        sp.sector_sources(db, levels, by_sector, housing="total"),
        db,
    )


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
    return {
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
