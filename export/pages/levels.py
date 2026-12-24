"""federal.json, ontario.json and toronto.json"""

from datetime import date
from typing import Any

from export import headlines as say
from export.common import (
    any_source_ref,
    bar,
    breaks,
    cad,
    compared_stat,
    note,
    ranked,
    share,
    source_ref,
    stacked,
    table,
    time_series,
    titled,
    year_end,
)
from export.config import GOVERNMENTS, MIN_TARGETS
from export.pages import spending as sp
from export.pages.salaries import public_salaries

CAPITAL = "toronto.capital_budget"
# Grey sectors on the site; two grey lines in one line chart could not be told apart.
GREY = {"environment", "culture_and_recreation", "other"}
BUDGET_LABEL = {
    "authority": "Approved by year-end",
    "budget": "Planned at start",
    "planned": "Planned at start",
}
BUDGET_WORDS = {
    "authority": "“Approved by year-end” is all the money approved for the year, including additions made during it.",
    "budget": "“Planned at start” is the plan approved at the start of the year.",
    "planned": "“Planned at start” is the department's own plan, published before the year began.",
}


def level_page(db, level):
    """Every section for one government. A section with no data for it is null."""
    by_sector = sp.sector_years(db)
    government = GOVERNMENTS[level]
    programs = sp.pick_source(db, level, government.program_source, need_actual=False)
    annual = annual_spending(db, level)
    budget_label = BUDGET_LABEL.get(programs[1]["budget_measure"], "Budget") if programs else None
    return {
        "answer": annual["headline"] if annual else None,
        "level": level,
        "stats": stats(db, level),
        "annual_spending": annual,
        "spending_timeline": timeline(db, level),
        "sector_spending": sector_spending(db, level, by_sector),
        "sector_share": sector_share(db, level, by_sector),
        "budget_vs_actual": budget_vs_actual(db, level),
        "organizations": organizations(db, programs),
        "programs": program_table(db, programs),
        "programs_budget_label": budget_label,
        "annual_accounts": annual_accounts(db, level),
        "payees": payees(db, level),
        **{
            section: builders[level](db) if level in builders else None
            for section, builders in SECTIONS.items()
        },
        "notes": NOTES[level],
    }


# --- Headline numbers ---------------------------------------------------------


def stats(db, level):
    shared = [*sp.total_stat(db, level), *sp.per_person_stat(db, level)]
    return shared + (EXTRA_STATS[level](db) if shared else [])


def federal_stats(db):
    gaps = {
        start: row["revenue"] - row["expenses"] for start, row in sp.monthly_years(sp.monthly(db)).items()
    }
    balance = compared_stat(
        "balance", "Revenue minus spending", "cad", gaps, lambda end: source_ref(sp.MONTHLY, end)
    )
    # A change in a gap reads as growth when the gap widens, so none is shown.
    return [{**item, "prior_value": None, "prior_label": None} for item in balance] + sp.debt_stat(db)


def ontario_stats(db):
    picked = sp.pick_source(db, "ontario", sp.QUARTERLY, need_actual=True)
    if not picked or picked[0] != sp.QUARTERLY:
        return []
    return compared_stat(
        "against_plan",
        "Spending above the original plan",
        "percent",
        {row["year_start"]: row["actual"] / row["budget"] - 1 for row in picked[2]},
        lambda end: source_ref(sp.QUARTERLY, end),
        convert=share,
    )


def toronto_stats(db):
    return [
        item
        for key, label, source in (
            ("operating", "Approved operating budget", sp.CITY),
            ("capital", "Approved capital budget", CAPITAL),
        )
        for item in compared_stat(
            key, label, "cad", yearly_budget(db, source), lambda end, source=source: source_ref(source, end)
        )
    ]


def yearly_budget(db, source):
    db.setup("spending_by_year")
    return {
        row["year_start"]: row["budget"]
        for row in db.rows("source_years")
        if row["source"] == source and row["budget"] is not None
    }


# --- Charts --------------------------------------------------------------------


def annual_spending(db, level):
    """Actual spending in complete years, for the lead chart (real, per person)."""
    source, years = sp.annual_totals(db, level)
    if not years:
        return None
    method = f"Complete fiscal years only. {sp.real_caveat(db, level)}".strip()
    block = time_series(
        [(level, "Spending", level, years)],
        "year",
        "cad",
        [any_source_ref(source, year_end(max(years)), method)],
        db,
        breaks(source),
    )
    return titled(block, say.per_person_trend(block, level, f"{GOVERNMENTS[level].name} spending"))


def timeline(db, level):
    """The finest grain published: months, quarters or, for the City, approved budgets."""
    government = GOVERNMENTS[level]
    source = government.timeline_source
    if source == sp.CITY:
        return budget_timeline(db, level)
    values, grain = (
        ({row["period_start"]: row["expenses"] for row in sp.monthly(db)}, "month")
        if source == sp.MONTHLY
        else (sp.quarterly(db), "quarter")
    )
    ref = any_source_ref(source, db.newest(source), sp.real_caveat(db, level))
    block = time_series([(level, "Spending", level, values)], grain, "cad", [ref], db, breaks(source))
    return titled(block, say.latest_year_run(block, level, f"{government.name} spending"))


def budget_timeline(db, level):
    operating, capital = yearly_budget(db, sp.CITY), yearly_budget(db, CAPITAL)
    if not operating:
        return None
    sources = [any_source_ref(sp.CITY, year_end(max(operating)), sp.real_caveat(db, level))]
    lines = [(level, "Operating budget", level, operating)]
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
    block = time_series(lines, "year", "cad", sources, db, breaks(sp.CITY, level))
    return titled(
        block,
        say.year_on_year(
            block,
            level,
            f"{GOVERNMENTS[level].label}'s approved operating budget for {{period}} is {{value}}",
        ),
    )


def sector_lines(db, level, by_sector):
    return [
        (db.sectors[name], name, level, sp.chart_years(db, level, name, years))
        for name, years in by_sector.get(level, {}).items()
        if any(abs(amount) >= sp.MIN_SECTOR for amount in years.values())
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
    block = time_series(lines[:8], "year", "cad", sources, db)
    return titled(block, say.biggest_mover(block, f"{GOVERNMENTS[level].mid_name} spending"))


def sector_share(db, level, by_sector):
    lines = [(key, name, years) for key, name, _, years in sector_lines(db, level, by_sector)]
    if not lines:
        return None
    block = stacked(lines, "year", sp.sector_sources(db, [level], by_sector, real=False, housing="line"))
    return titled(block, say.shares(block, f"{GOVERNMENTS[level].mid_name} spending"))


def budget_ref(picked):
    source, year, _ = picked
    words = BUDGET_WORDS.get(year["budget_measure"], "")
    return any_source_ref(source, year_end(year["year_start"]), words)


def budget_vs_actual(db, level):
    """The largest bodies' budgets beside what they spent, or what the City has: its police."""
    picked = sp.pick_source(db, level, GOVERNMENTS[level].organization_source, need_actual=True)
    # Whole-budget actuals from the budget files stop in 2010, so they are not used.
    if not picked or picked[0] == sp.CITY:
        return PARTIAL_BUDGETS[level](db) if level in PARTIAL_BUDGETS else None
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
    if not rows:
        return None
    block = {
        "headline": None,
        "fiscal_year": year["fiscal_year"],
        "scope": None,
        "budget_label": BUDGET_LABEL.get(year["budget_measure"], "Budget"),
        "rows": rows,
        "sources": [ref],
    }
    return titled(block, say.under_budget(block, GOVERNMENTS[level].bodies))


def police_budget(db):
    """Toronto publishes recent actual spending as data for the police only."""
    if not db.has("raw.toronto_police_by_command"):
        return None
    rows = [row for row in db.rows("police_commands") if row["budget"] and row["actual"] is not None]
    if not rows:
        return None
    year = rows[0]["year"]
    block = {
        "headline": None,
        "scope": "Police",
        "budget_label": BUDGET_LABEL["budget"],
        "fiscal_year": str(year),
        "rows": [
            {"label": row["command"], "budget": cad(row["budget"]), "actual": cad(row["actual"])}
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
    return titled(block, say.under_budget(block, GOVERNMENTS["toronto"].bodies))


def organizations(db, picked):
    if not picked:
        return None
    source, year, _ = picked
    measure = "actual" if year["is_complete"] and year["actual"] else "budget"
    found = {}
    for row in db.rows("program_year", {"source": source, "fiscal_year": year["fiscal_year"]}):
        body = found.setdefault(
            row["organization"], {"total": 0, "programs": {}, "sectors": {}, "program_sectors": {}}
        )
        amount = row[measure] or 0
        name = row["program"] or "Not split by program"
        body["total"] += amount
        body["programs"][name] = body["programs"].get(name, 0) + amount
        body["sectors"][row["sector"]] = body["sectors"].get(row["sector"], 0) + amount
        split = body["program_sectors"].setdefault(name, {})
        split[row["sector"]] = split.get(row["sector"], 0) + amount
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
                {
                    "label": label,
                    "value": cad(amount),
                    "sector": db.sectors.get(largest(body["program_sectors"][label])),
                    "children": [],
                }
                for label, amount in programs[:8]
                if cad(amount) > 0
            ]
            rest = cad(body["total"]) - sum(child["value"] for child in children)
            if rest < 0:
                children = []
            elif rest > 0:
                children.append({"label": "Other programs", "value": rest, "sector": None, "children": []})
        sector = largest(body["sectors"])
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
    block = {
        "headline": None,
        "fiscal_year": year["fiscal_year"],
        "measure": measure,
        "nodes": nodes,
        "sources": [ref],
    }
    return titled(block, say.treemap(block))


def largest(amounts):
    """The key with the most money in {key: dollars}."""
    return max(amounts.items(), key=lambda item: (item[1], item[0] or ""))[0]


def results_by_year(db):
    rows = db.rows("targets_by_year") if db.has("raw.infobase_results") else []
    if not rows:
        return None
    block = {"headline": None, "rows": rows, "sources": [results_ref(rows[-1]["fiscal_year"])]}
    return titled(block, say.targets_by_year(block))


def results_by_department(db):
    found = db.rows("targets_by_department") if db.has("raw.infobase_results") else []
    kept = [row for row in found if row["assessed"] >= MIN_TARGETS]
    if not kept:
        return None
    assessed = sum(row["assessed"] for row in found)
    block = {
        "headline": None,
        "fiscal_year": found[0]["fiscal_year"],
        "min_targets": MIN_TARGETS,
        "left_out": len(found) - len(kept),
        "overall": share(assessed - sum(row["missed"] for row in found), assessed),
        "rows": [
            {
                "organization": row["organization"],
                "met": row["assessed"] - row["missed"],
                "assessed": row["assessed"],
                "share_met": share(row["assessed"] - row["missed"], row["assessed"]),
            }
            for row in sorted(kept, key=lambda row: (-row["assessed"], row["organization"]))
        ],
        "sources": [results_ref(found[0]["fiscal_year"])],
    }
    return titled(block, say.targets_by_department(block))


def results_ref(fiscal_year):
    """The results tables are part of the same InfoBase dataset as program spending."""
    ref = source_ref(
        "federal.infobase_program",
        date(int(fiscal_year[:4]) + 1, 3, 31),
        "Departments set their own targets, and some are easier than others, so a high share is not a grade. Targets with no "
        "result yet are not counted as met or not met.",
    )
    return {**ref, "name": "GC InfoBase, results indicators"}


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
    source = GOVERNMENTS[level].accounts_source
    rows = sp.accounts(db, source) if source else []
    if not rows:
        return None
    end = year_end(max(row["year_start"] for row in rows))
    method = sp.real_caveat(db, level)
    if source == sp.CITY_ACTUAL:
        text = (
            f"{sp.source_caveat(source)} Includes depreciation. Revenue includes grants and charges meant for "
            f"building projects, so revenue above spending is not spare cash. The 2025 return was filed in "
            f"December 2026 and may still be revised. The way public housing is counted changed in 2013, which lowers later "
            f"years by a few percent."
        )
    else:
        text = (
            f"{sp.source_caveat(source)} Revenue is missing from the files for 2014–15, 2015–16 and 2020–21."
        )
    lines = [
        ("spending", "Spending", level, {row["year_start"]: row["spending"] for row in rows}),
        ("revenue", "Revenue", level, {row["year_start"]: row["revenue"] for row in rows}),
    ]
    detail = db.rows("annual_accounts_rows", {"source": source})
    chart = time_series(
        lines, "year", "cad", [source_ref(source, end, f"{text} {method}".strip())], db, breaks(source)
    )
    return {
        "timeline": titled(
            chart,
            say.year_on_year(
                chart, "spending", f"{GOVERNMENTS[level].name} spending was {{value}} in {{period}}"
            ),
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
    db.setup("vendor_key")
    rows = db.rows("ontario_suppliers")
    if not rows:
        return None
    block = ranked(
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
    return titled(
        block,
        say.top_bar(block, "Ontario ministries paid {name} {value} in {period}, the most of any supplier"),
    )


def spending_by_type(db):
    rows = db.rows("federal_objects")
    if not rows:
        return None
    block = ranked(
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
    return titled(block, say.top_share(block, "department spending"))


def revenue_sources(db):
    rows = db.rows("toronto_revenue")
    if not rows:
        return None
    year = rows[0]["fiscal_year"]
    names = {"Other Revenue": "Property tax and other revenue"}
    block = ranked(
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
    return titled(block, say.top_share(block, "the operating budget's money"))


def payees(db, level):
    rows = db.rows("payees", {"level": level})
    if not rows:
        return None
    found = db.con.execute(
        "SELECT source, max(period_end) FROM core.payments WHERE level = ? GROUP BY source ORDER BY source",
        [level],
    ).fetchall()
    refs = [any_source_ref(source, end) for source, end in found]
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
            "budget_vs_actual",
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
            "The jump that year is mostly this change, not new spending, so the line is cut there.",
            "spending_timeline",
        ),
        note(
            "Two sets of figures",
            "The quarterly figures are early and unaudited. The yearly accounts are audited but use a different "
            "grouping of ministries. They cannot be joined into one line.",
            "annual_accounts",
        ),
        note(
            "Long-term care",
            "Since that change, offsets between the province and the bodies it funds are booked under “Other "
            "Programs” in some ministries, with negative amounts. Long-Term Care is the largest case.",
            "budget_vs_actual",
        ),
    ],
    "toronto": [
        note(
            "Actual spending and the budget are counted differently",
            "Actual spending covers every city agency and includes depreciation. "
            "The operating budget leaves some of that out. The gap between them is not money over or under budget.",
            "annual_accounts",
        ),
        note(
            "Do not add the operating and capital budgets",
            "Part of the operating budget is money set aside for capital projects, "
            "so adding the two would count it twice.",
            "spending_timeline",
        ),
        note(
            "The 2022 to 2026 operating budgets look smaller than they are",
            "From 2022 the files leave out most of what Toronto Water puts into its "
            "reserves, about $1.0–1.2 billion a year. The line is cut there, because 2021 and 2022 cannot be compared.",
            "spending_timeline",
        ),
        note(
            "Budget totals are gross",
            "They include charges that one division bills another.",
            "organizations",
        ),
    ],
}

# Used where no whole-government source sets budgets beside actual spending.
PARTIAL_BUDGETS = {"toronto": police_budget}
EXTRA_STATS = {"federal": federal_stats, "ontario": ontario_stats, "toronto": toronto_stats}
# Sections only some governments publish data for: {field in LevelPageData: {level: builder}}.
SECTIONS = {
    "results_by_year": {"federal": results_by_year},
    "results_by_department": {"federal": results_by_department},
    "spending_by_type": {"federal": spending_by_type},
    "revenue_sources": {"toronto": revenue_sources},
    "top_suppliers": {"ontario": top_suppliers},
    "public_salaries": {"ontario": public_salaries},
}
