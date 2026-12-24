"""federal.json, ontario.json and toronto.json"""

from datetime import date
from typing import Any

from export.common import (
    bar,
    cad,
    note,
    ranked,
    share,
    source_ref,
    stacked,
    stat,
    table,
    time_series,
    year_after,
    year_end,
    year_label,
)
from export.pages import spending as sp
from export.pages.salaries import public_salaries

CAPITAL = "toronto.capital_budget"
# Grey sectors on the site; two grey lines in one line chart could not be told apart.
GREY = {"environment", "culture_and_recreation", "other"}
BUDGET_WORDS = {
    "authority": "“Budget” is the spending authority approved by the end of the year, including additions made during it.",
    "budget": "“Budget” is the plan approved at the start of the year.",
    "planned": "“Budget” is the department's own plan, published before the year began.",
}


def level_page(db, level):
    by_sector = sp.sector_years(db)
    comparison = sp.pick_source(db, level, sp.ORGANIZATION_SOURCES[level], need_actual=True)
    programs = sp.pick_source(db, level, sp.PROGRAM_SOURCES[level], need_actual=False)
    return {
        "level": level,
        "stats": {"federal": federal_stats, "ontario": ontario_stats, "toronto": toronto_stats}[level](
            db, by_sector
        ),
        "spending_timeline": timeline(db, level),
        "sector_spending": sector_spending(db, level, by_sector),
        "sector_share": sector_share(db, level, by_sector),
        # The City's only whole-budget actuals are from 2010, so its page shows the police.
        "budget_vs_actual": police_budget(db) if level == "toronto" else budget_vs_actual(db, comparison),
        "organizations": organizations(db, programs),
        "programs": program_table(db, programs),
        "spending_by_type": spending_by_type(db) if level == "federal" else None,
        "revenue_sources": revenue_sources(db) if level == "toronto" else None,
        "annual_accounts": annual_accounts(db, level),
        "top_suppliers": top_suppliers(db) if level == "ontario" else None,
        "payees": payees(db, level),
        "public_salaries": public_salaries(db) if level == "ontario" else None,
        "notes": NOTES[level],
    }


# --- Headline numbers ---------------------------------------------------------


def federal_stats(db, by_sector):
    years = sp.monthly_years(sp.monthly(db))
    if not years:
        return []
    now = max(years)
    before = year_after(now, -1)
    old = years.get(before, {})
    source = source_ref(sp.MONTHLY, year_end(now))
    label, prior = year_label(now), year_label(before)

    def per_person(start):
        return cad(
            db.deflator.per_person(years.get(start, {}).get("expenses"), "federal", start, year_end(start))
        )

    return [
        stat(
            "spending",
            "Total spending",
            cad(years[now]["expenses"]),
            "cad",
            label,
            source,
            cad(old.get("expenses")),
            prior,
        ),
        stat(
            "per_person",
            "Spending per person, after inflation",
            per_person(now),
            "cad",
            f"{label}, in {db.deflator.base_year} dollars",
            source,
            per_person(before),
            prior,
        ),
        stat(
            "balance",
            "Revenue minus spending",
            cad(years[now]["revenue"] - years[now]["expenses"]),
            "cad",
            label,
            source,
        ),
        stat(
            "debt_charges",
            "Interest on debt",
            cad(years[now]["debt_charges"]),
            "cad",
            label,
            source,
            cad(old.get("debt_charges")),
            prior,
        ),
    ]


def ontario_stats(db, by_sector):
    years = sp.quarterly_years(sp.quarterly(db))
    if not years:
        return []
    now = max(years)
    before = year_after(now, -1)
    label, prior = year_label(now), year_label(before)
    source = source_ref(sp.QUARTERLY, year_end(now))

    def per_person(start):
        return cad(db.deflator.per_person(years.get(start), "ontario", start, year_end(start)))

    result = [
        stat(
            "spending", "Total spending", cad(years[now]), "cad", label, source, cad(years.get(before)), prior
        ),
        stat(
            "per_person",
            "Spending per person, after inflation",
            per_person(now),
            "cad",
            f"{label}, in {db.deflator.base_year} dollars",
            source,
            per_person(before),
            prior,
        ),
    ]
    picked = sp.pick_source(db, "ontario", sp.QUARTERLY, need_actual=True)
    if picked and picked[0] == sp.QUARTERLY:
        ratios = {row["year_start"]: row["actual"] / row["budget"] - 1 for row in picked[2]}
        result.append(
            stat(
                "against_plan",
                "Spending above the original plan",
                share(ratios.get(now)),
                "percent",
                label,
                source,
                share(ratios.get(before)),
                prior,
            )
        )
    return result


def toronto_stats(db, by_sector):
    result = []
    spent = {row["year_start"]: row["spending"] for row in sp.accounts(db, sp.CITY_ACTUAL)}
    if spent:
        now = max(spent)
        before = year_after(now, -1)
        source = source_ref(sp.CITY_ACTUAL, year_end(now))

        def spent_per_person(start):
            return cad(db.deflator.per_person(spent.get(start), "toronto", start, year_end(start)))

        result += [
            stat(
                "spending",
                "Actual spending",
                cad(spent[now]),
                "cad",
                year_label(now),
                source,
                cad(spent.get(before)),
                year_label(before),
            ),
            stat(
                "spending_per_person",
                "Actual spending per person, after inflation",
                spent_per_person(now),
                "cad",
                f"{year_label(now)}, in {db.deflator.base_year} dollars",
                source,
                spent_per_person(before),
                year_label(before),
            ),
        ]
    city = yearly_budget(db, sp.CITY)
    if city:
        now = max(city)
        before = year_after(now, -1)
        result.append(
            stat(
                "operating",
                "Approved operating budget",
                cad(city[now]),
                "cad",
                year_label(now),
                source_ref(sp.CITY, year_end(now)),
                cad(city.get(before)),
                year_label(before),
            )
        )
    capital = yearly_budget(db, CAPITAL)
    if capital:
        now = max(capital)
        before = year_after(now, -1)
        result.append(
            stat(
                "capital",
                "Approved capital budget",
                cad(capital[now]),
                "cad",
                year_label(now),
                source_ref(CAPITAL, year_end(now)),
                cad(capital.get(before)),
                year_label(before),
            )
        )
    return result


def yearly_budget(db, source):
    db.setup("spending_by_year")
    return {
        row["year_start"]: row["budget"]
        for row in db.rows("source_years")
        if row["source"] == source and row["budget"] is not None
    }


# --- Charts --------------------------------------------------------------------


def timeline(db, level):
    if level == "federal":
        months = {row["period_start"]: row["expenses"] for row in sp.monthly(db)}
        source = source_ref(
            sp.MONTHLY, db.newest(sp.MONTHLY), f"{sp.source_caveat(sp.MONTHLY)} {sp.real_caveat(db, level)}"
        )
        return time_series([(level, "Spending", level, months)], "month", "cad", [source], db)
    if level == "ontario":
        source = source_ref(
            sp.QUARTERLY,
            db.newest(sp.QUARTERLY),
            f"{sp.source_caveat(sp.QUARTERLY)} {sp.real_caveat(db, level)}",
        )
        change = [{"date": "2024-04-01", "label": "Wider scope", "kind": "other"}]
        return time_series(
            [(level, "Spending", level, sp.quarterly(db))], "quarter", "cad", [source], db, change
        )
    operating, capital = yearly_budget(db, sp.CITY), yearly_budget(db, CAPITAL)
    if not operating:
        return None
    sources = [
        source_ref(
            sp.CITY, year_end(max(operating)), f"{sp.source_caveat(sp.CITY)} {sp.real_caveat(db, level)}"
        )
    ]
    lines = [("toronto", "Operating budget", level, operating)]
    if capital:
        lines.append(("capital", "Capital budget", level, capital))
        sources.append(
            source_ref(
                CAPITAL,
                year_end(max(capital)),
                "The first year of each ten-year plan. Do not add it to the operating budget, which already "
                "contains money set aside for capital. The 2014 file is incomplete and left out.",
            )
        )
    return time_series(lines, "year", "cad", sources, db)


def sector_lines(db, level, by_sector):
    return [
        (db.sectors[name], name, level, sp.chart_years(db, level, name, years))
        for name, years in by_sector.get(level, {}).items()
        if any(abs(amount) >= 1e6 for amount in years.values())
    ]


def sector_spending(db, level, by_sector):
    found = sector_lines(db, level, by_sector)
    newest = max((max(line[3]) for line in found), default=None)
    lines = sorted(
        (line for line in found if line[0] not in GREY),
        key=lambda line: (-(line[3].get(newest) or 0), line[0]),
    )
    sources = sp.sector_sources(db, [level], by_sector, housing="line")
    if sources:
        sources[0]["caveat"] += " Environment, culture and unclassified amounts are in the share chart only."
    return time_series(lines[:8], "year", "cad", sources, db)


def sector_share(db, level, by_sector):
    lines = [(key, name, years) for key, name, _, years in sector_lines(db, level, by_sector)]
    return (
        stacked(lines, "year", sp.sector_sources(db, [level], by_sector, real=False, housing="line"))
        if lines
        else None
    )


def budget_ref(picked):
    source, year, _ = picked
    words = BUDGET_WORDS.get(year["budget_measure"], "")
    return db_source_ref(source, year_end(year["year_start"]), words)


def db_source_ref(source, as_of, extra=""):
    """source_ref() that also accepts a loader this package has no description for."""
    from export.sources import SOURCES

    if source not in SOURCES:
        return {
            "name": source,
            "url": "",
            "as_of": as_of.isoformat() if as_of else None,
            "caveat": extra or None,
        }
    return source_ref(source, as_of, f"{extra} {sp.source_caveat(source)}".strip() or None)


def budget_vs_actual(db, picked):
    if not picked:
        return None
    source, year, _ = picked
    rows = [
        {"label": row["organization"], "budget": cad(row["budget"]), "actual": cad(row["actual"])}
        for row in db.rows("organization_year", {"source": source, "fiscal_year": year["fiscal_year"]})
        if row["budget"] and row["actual"] is not None
    ][:15]
    ref = budget_ref(picked)
    if source == sp.QUARTERLY:
        ref["caveat"] += (
            " Long-Term Care looks far under plan because accounting offsets between the province and the bodies "
            "it funds are booked there; read it together with Health."
        )
    return {"fiscal_year": year["fiscal_year"], "rows": rows, "sources": [ref]} if rows else None


def police_budget(db):
    """Toronto publishes recent actual spending as data for the police only."""
    if not db.has("raw.toronto_police_by_command"):
        return None
    rows = [row for row in db.rows("police_commands") if row["budget"] and row["actual"] is not None]
    if not rows:
        return None
    year = rows[0]["year"]
    return {
        "fiscal_year": str(year),
        "rows": [
            {"label": f"Police: {row['command']}", "budget": cad(row["budget"]), "actual": cad(row["actual"])}
            for row in rows[:15]
        ],
        "sources": [
            source_ref(
                "toronto.police_budget",
                date(year, 12, 31),
                "Police only. The City publishes no data file that sets other divisions' budgets beside what they spent. "
                "Amounts are before revenue.",
            )
        ],
    }


def organizations(db, picked):
    if not picked:
        return None
    source, year, _ = picked
    measure = "actual" if year["is_complete"] and year["actual"] else "budget"
    found = {}
    for row in db.rows("program_year", {"source": source, "fiscal_year": year["fiscal_year"]}):
        body = found.setdefault(row["organization"], {"total": 0, "programs": {}, "sectors": {}})
        amount = row[measure] or 0
        name = row["program"] or "Not split by program"
        body["total"] += amount
        body["programs"][name] = body["programs"].get(name, 0) + amount
        body["sectors"][row["sector"]] = body["sectors"].get(row["sector"], 0) + amount
    nodes: list[dict[str, Any]] = []
    for name, body in sorted(found.items(), key=lambda item: (-item[1]["total"], item[0])):
        if cad(body["total"]) <= 0:
            continue
        children: list[dict[str, Any]] = []
        programs = sorted(body["programs"].items(), key=lambda item: (-item[1], item[0]))
        # "Other programs" is what remains of the net total, so negative lines (accounting
        # offsets, revenue) are netted there. If they outweigh the rest, no split is shown.
        if len(programs) > 1:
            children = [
                {"label": label, "value": cad(amount), "sector": None, "children": []}
                for label, amount in programs[:8]
                if cad(amount) > 0
            ]
            rest = cad(body["total"]) - sum(child["value"] for child in children)
            if rest < 0:
                children = []
            elif rest > 0:
                children.append({"label": "Other programs", "value": rest, "sector": None, "children": []})
        sector = max(body["sectors"].items(), key=lambda item: (item[1], item[0]))[0]
        value = sum(child["value"] for child in children) if children else cad(body["total"])
        nodes.append({"label": name, "value": value, "sector": db.sectors.get(sector), "children": children})
    if len(nodes) > 30:
        rest = nodes[29:]
        nodes = [
            *nodes[:29],
            {
                "label": f"{len(rest)} smaller organizations",
                "value": sum(n["value"] for n in rest),
                "sector": None,
                "children": [],
            },
        ]
    if not nodes:
        return None
    ref = budget_ref(picked)
    if measure == "actual":
        ref["caveat"] = sp.source_caveat(source) or None
    ref["caveat"] = (
        f"{ref['caveat'] or ''} Negative entries, such as accounting offsets, are netted within each organization.".strip()
    )
    return {"fiscal_year": year["fiscal_year"], "measure": measure, "nodes": nodes, "sources": [ref]}


def program_table(db, picked):
    if not picked:
        return None
    source, year, _ = picked
    rows = []
    for row in db.rows("program_year", {"source": source, "fiscal_year": year["fiscal_year"]}):
        budget, actual = row["budget"], row["actual"]
        rows.append(
            {
                "organization": row["organization"],
                "program": row["program"],
                "sector": db.sectors.get(row["sector"]),
                "fiscal_year": year["fiscal_year"],
                "budget": cad(budget),
                "actual": cad(actual),
                # A share of a negative or tiny budget says nothing useful.
                "variance": share(actual - budget, budget)
                if actual is not None and budget and budget >= 1e5
                else None,
            }
        )
    return table(rows[:2000], [budget_ref(picked)], len(rows))


def annual_accounts(db, level):
    """Yearly actual spending and revenue from one source of accounts."""
    source = {"ontario": sp.STATEMENTS, "toronto": sp.CITY_ACTUAL}.get(level)
    rows = sp.accounts(db, source) if source else []
    if not rows:
        return None
    end = year_end(max(row["year_start"] for row in rows))
    method = sp.real_caveat(db, level)
    if level == "toronto":
        text = (
            f"{sp.source_caveat(source)} Includes depreciation. Revenue includes grants and charges meant for "
            f"building projects, so revenue above spending is not spare cash. The 2025 return was filed in "
            f"December 2026 and may still be revised. The way public housing is counted changed in 2013, which lowers later "
            f"years by a few percent."
        )
        events = [{"date": "2013-01-01", "label": "Housing counted differently", "kind": "other"}]
    else:
        text = (
            f"{sp.source_caveat(source)} Revenue is missing from the files for 2014–15, 2015–16 and 2020–21."
        )
        events = []
    lines = [
        ("spending", "Spending", level, {row["year_start"]: row["spending"] for row in rows}),
        ("revenue", "Revenue", level, {row["year_start"]: row["revenue"] for row in rows}),
    ]
    detail = db.rows("annual_accounts_rows", {"source": source})
    return {
        "timeline": time_series(
            lines, "year", "cad", [source_ref(source, end, f"{text} {method}".strip())], db, events
        ),
        "rows": table(
            [
                {
                    "fiscal_year": row["fiscal_year"],
                    "organization": row["organization"],
                    "program": row["program"],
                    "sector": db.sectors.get(row["sector"]),
                    "actual": cad(row["actual"]),
                }
                for row in detail
            ],
            [source_ref(source, end, text)],
        ),
    }


def top_suppliers(db):
    rows = db.rows("ontario_suppliers")
    if not rows:
        return None
    return ranked(
        [
            bar(
                row["payee"],
                cad(row["amount"]),
                None,
                f"{row['ministries']} ministries" if row["ministries"] > 1 else None,
            )
            for row in rows
            if row["amount"] > 0
        ],
        "cad",
        rows[0]["fiscal_year"],
        [
            source_ref(
                "ontario.payments",
                rows[0]["period_end"],
                "Paid for goods and services by ministries. Ontario publishes no list of contracts, so how a supplier was chosen is not "
                "known. Hospitals and agencies buy separately and are not included.",
            )
        ],
    )


def spending_by_type(db):
    rows = db.rows("federal_objects")
    if not rows:
        return None
    return ranked(
        [bar(row["category"], cad(row["amount"])) for row in rows],
        "cad",
        rows[0]["fiscal_year"],
        [
            source_ref(
                "federal.infobase_object",
                rows[0]["period_end"],
                f"{sp.source_caveat('federal.infobase_object')} Before money departments earn themselves.",
            )
        ],
    )


def revenue_sources(db):
    rows = db.rows("toronto_revenue")
    if not rows:
        return None
    year = rows[0]["fiscal_year"]
    names = {"Other Revenue": "Property tax and other revenue"}
    return ranked(
        [bar(names.get(row["category"], row["category"]), cad(row["amount"])) for row in rows],
        "cad",
        year,
        [
            source_ref(
                sp.CITY,
                date(int(year), 12, 31),
                "Approved budget. The file does not show property tax on its own line. Charges between divisions "
                "are left out.",
            )
        ],
    )


def payees(db, level):
    rows = db.rows("payees", {"level": level})
    if not rows:
        return None
    found = db.con.execute(
        "SELECT source, max(period_end) FROM core.payments WHERE level = ? GROUP BY source ORDER BY source",
        [level],
    ).fetchall()
    refs = [db_source_ref(source, end) for source, end in found]
    if [source for source, _ in found] == ["toronto.consulting"]:
        refs[0]["caveat"] = (
            f"Consultants only, paid in {rows[0]['fiscal_year']}. The City does not publish all its payments."
        )
    return table(
        [
            {
                "organization": row["organization"],
                "payee": row["payee"],
                "payment_type": row["payment_type"],
                "amount": cad(row["amount"]),
            }
            for row in rows
        ],
        refs,
        rows[0]["total_rows"],
    )


NOTES = {
    "federal": [
        note(
            "Two ways of counting",
            "The monthly total counts costs when they arise and includes Employment Insurance and benefits "
            "paid through the tax system. Department figures count money as it is spent and leave those out, so they add up to "
            "tens of billions less. Both are right for what they measure.",
        ),
        note(
            "Transfers",
            "Large amounts go to provinces and people. They count as federal spending here, and again as the "
            "province's spending on the Ontario page.",
        ),
    ],
    "ontario": [
        note(
            "A break in the figures",
            "From 2024–25 the quarterly figures take in hospitals, school boards, colleges and agencies. "
            "The jump that year is mostly this change, not new spending.",
        ),
        note(
            "Two sets of figures",
            "The quarterly figures are early and unaudited. The yearly accounts are audited but use a different "
            "grouping of ministries. They cannot be joined into one line.",
        ),
        note(
            "Long-term care",
            "Since that change, offsets between the province and the bodies it funds are booked under “Other "
            "Programs” in some ministries, with negative amounts. Long-Term Care is the largest case.",
        ),
    ],
    "toronto": [
        note(
            "Actual spending and the budget are counted differently",
            "Actual spending covers every city agency and includes depreciation. "
            "The operating budget leaves some of that out. The gap between them is not money over or under budget.",
        ),
        note(
            "Do not add the operating and capital budgets",
            "Part of the operating budget is money set aside for capital projects, "
            "so adding the two would count it twice.",
        ),
        note(
            "The 2022 to 2026 operating budgets look smaller than they are",
            "From 2022 the files leave out most of what Toronto Water puts into its "
            "reserves, about $1.0–1.2 billion a year. The flat line between 2021 and 2022 comes from this.",
        ),
        note("Budget totals are gross", "They include charges that one division bills another."),
    ],
}
