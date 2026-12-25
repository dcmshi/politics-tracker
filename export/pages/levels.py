"""federal.json, ontario.json and toronto.json"""

from datetime import date
from typing import Any

from export import headlines as say
from export.common import (
    answer,
    bar,
    breaks,
    cad,
    compared_stat,
    missing_years,
    note,
    period_end,
    ranked,
    share,
    stacked,
    table,
    time_series,
    titled,
    whole,
    year_end,
    year_label,
)
from export.config import GOVERNMENTS, MIN_PLAN, MIN_TARGETS
from export.counts import DEBT, difference, explain, headline_totals, provincial_health, sector_years, way_ref
from export.pages import finance_sections as finances
from export.pages import spending as sp
from export.pages.salaries import public_salaries
from export.sources import BASES, SOURCES

CAPITAL = "toronto.capital_budget"
BY_TYPE = "federal.infobase_object"
PUBLIC_DEBT = "Public debt charges"  # as the source by type names interest
# Grey sectors on the site; two grey lines in one line chart could not be told apart.
GREY = {"environment", "culture_and_recreation", "other"}
BUDGET_LABEL = {
    "authority": "Approved by year-end",
    "budget": "Planned at start",
    "planned": "Planned at start",
}
# What the revenue line holds, where spending is not all it is for.
REVENUE_WORDS = {
    "toronto": "Revenue includes grants and charges meant for building projects, so revenue above spending is not spare cash."
}
BUDGET_WORDS = {
    "authority": "“Approved by year-end” is all the money approved for the year, including additions made during it.",
    "budget": "“Planned at start” is the plan approved at the start of the year.",
    "planned": "“Planned at start” is the department's own plan, published before the year began.",
}


def level_page(db, level):
    """Every section for one government. A section with no data for it is null."""
    by_sector = sector_years(db)
    government = GOVERNMENTS[level]
    programs = sp.pick_source(db, level, government.program_source, need_actual=False)
    annual = annual_spending(db, level)
    budget_label = BUDGET_LABEL.get(programs[1]["budget_measure"], "Budget") if programs else None
    page = {
        **answer(annual),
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
    }
    return {
        **page,
        "differences": explain(
            db,
            page,
            {field: (level,) for field in page if field not in finances.NOT_ALL_SPENDING},
            by_purpose={"sector_share"},
        )
        + interest_apart(db, level, page["spending_by_type"]),
        "notes": NOTES[level] + finances.NOTES.get(level, []),
    }


def interest_apart(db, level, by_type):
    """Interest is a bar of the chart by type as well as a headline number, from another count."""
    row = next((row for row in (by_type or {}).get("rows", []) if row["label"] == PUBLIC_DEBT), None)
    if not row:
        return []
    shown = (row["value"], by_type["wholes"][0]["amount"])
    basis = SOURCES[BY_TYPE]["basis"]
    year = date(int(by_type["period_label"][:4]), GOVERNMENTS[level].first_month, 1)
    found = difference(db, level, "spending_by_type", basis, year, DEBT, shown)
    return [found] if found else []


# --- Headline numbers ---------------------------------------------------------


def stats(db, level):
    shared = [*sp.total_stat(db, level), *sp.per_person_stat(db, level)]
    return shared + (EXTRA_STATS[level](db) if shared else [])


def federal_stats(db):
    gaps = {
        start: sum((row["revenue"] or 0) - (row["expenses"] or 0) for row in months)
        for start, months in sp.by_fiscal_year(sp.monthly(db)).items()
        if len(months) == 12
    }
    balance = compared_stat(
        "balance", "Revenue minus spending", "cad", gaps, lambda end: db.ref(sp.MONTHLY, end)
    )
    # A change in a gap reads as growth when the gap widens, so none is shown.
    return [{**item, "prior_value": None, "prior_label": None} for item in balance] + sp.debt_stat(
        db, "federal"
    )


def ontario_stats(db):
    picked = sp.pick_source(db, "ontario", sp.QUARTERLY, need_actual=True)
    if not picked or picked[0] != sp.QUARTERLY:
        return []
    plans = {row["year_start"]: row["budget"] for row in picked[2]}
    return compared_stat(
        "against_plan",
        "Spending above the original plan",
        "percent",
        {row["year_start"]: row["actual"] / row["budget"] - 1 for row in picked[2]},
        lambda end: db.ref(sp.QUARTERLY, end),
        convert=share,
        wholes=lambda start: [whole(plans[start], f"plan for {year_label(start)}", "ontario")],
    )


def toronto_stats(db):
    return [
        item
        for key, label, source in (
            ("operating", "Approved operating budget", sp.CITY),
            ("capital", "Approved capital budget", CAPITAL),
        )
        for item in compared_stat(
            key, label, "cad", yearly_budget(db, source), lambda end, source=source: db.ref(source, end)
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
    years = headline_totals(db, level)
    if not years:
        return None
    basis = GOVERNMENTS[level].ways[0]
    method = f"Complete fiscal years only. {sp.real_caveat(db, level)}".strip()
    block = time_series(
        [(level, "Spending", level, years)],
        "year",
        "cad",
        [way_ref(db, basis, year_end(max(years)), method)],
        db,
        breaks(BASES[basis].source),
    )
    block["wholes"] = sp.headline_whole(level, years)(max(years))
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
    ref = db.ref(source, extra=sp.real_caveat(db, level))
    block = time_series([(level, "Spending", level, values)], grain, "cad", [ref], db, breaks(source))
    return titled(block, say.latest_year_run(block, level, f"{government.name} spending"))


def budget_timeline(db, level):
    operating, capital = yearly_budget(db, sp.CITY), yearly_budget(db, CAPITAL)
    if not operating:
        return None
    sources = [db.ref(sp.CITY, year_end(max(operating)), extra=sp.real_caveat(db, level))]
    lines = [(level, "Operating budget", level, operating)]
    if capital:
        lines.append(("capital", "Capital budget", level, capital))
        starts = [day for day in operating if min(capital) <= day <= max(capital)]
        gaps = missing_years(capital, starts)
        sources.append(
            db.ref(
                CAPITAL,
                year_end(max(capital)),
                "The first year of each ten-year plan."
                + (f" No complete plan is published for {gaps}." if gaps else ""),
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


def sector_spending(db, level, by_sector):
    found = sp.sector_lines(db, level, by_sector)
    newest = max((max(line[3]) for line in found), default=None)
    lines = sorted(
        (line for line in found if line[0] not in GREY),
        key=lambda line: (-(line[3].get(newest) or 0), line[0]),
    )[:8]
    sources = sp.sector_sources(db, [level], by_sector)
    if sources:
        sources[0]["caveat"] = " ".join(
            filter(
                None,
                [
                    sources[0]["caveat"],
                    "Environment, culture and unclassified amounts are in the share chart only.",
                ],
            )
        )
    events = [event for key, name, *_ in lines for event in sp.sector_breaks(level, name, key)]
    block = time_series(lines, "year", "cad", sources, db, events)
    return titled(block, say.biggest_mover(block, f"{GOVERNMENTS[level].mid_name} spending"))


def sector_share(db, level, by_sector):
    lines = [(key, name, years) for key, name, _, years in sp.sector_lines(db, level, by_sector)]
    if not lines:
        return None
    sources = sp.sector_sources(db, [level], by_sector, real=False)
    block = stacked(lines, "year", sources, events=sp.sector_breaks(level))
    return titled(block, say.shares(block, f"{GOVERNMENTS[level].mid_name} spending"))


def budget_ref(db, picked, extra=""):
    source, year, _ = picked
    words = [BUDGET_WORDS.get(year["budget_measure"]), extra]
    return db.ref(source, year_end(year["year_start"]), extra=" ".join(filter(None, words)))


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
    if not rows:
        return None
    block = {
        "headline": None,
        "fiscal_year": year["fiscal_year"],
        "scope": None,
        "budget_label": BUDGET_LABEL.get(year["budget_measure"], "Budget"),
        "rows": rows,
        "sources": [budget_ref(db, picked)],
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
            db.ref(
                "toronto.police_budget",
                date(year, 12, 31),
                "The City publishes no data file that sets other divisions' budgets beside what they spent.",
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
    netted = "Negative entries, such as accounting offsets, are netted within each organization."
    ref = (
        db.ref(source, year_end(year["year_start"]), extra=netted)
        if measure == "actual"
        else budget_ref(db, picked, netted)
    )
    block = {
        "headline": None,
        "fiscal_year": year["fiscal_year"],
        "measure": measure,
        "wholes": [whole(sum(node["value"] for node in nodes), year["fiscal_year"], year["level"])],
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
    block = {"headline": None, "rows": rows, "sources": [results_ref(db, rows[-1]["fiscal_year"])]}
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
        "sources": [results_ref(db, found[0]["fiscal_year"])],
    }
    return titled(block, say.targets_by_department(block))


def results_ref(db, fiscal_year):
    """The results tables are part of the same InfoBase dataset as program spending."""
    ref = db.ref(
        "federal.infobase_program",
        date(int(fiscal_year[:4]) + 1, 3, 31),
        "Departments set their own targets, and some are easier than others, so a high share is not a grade. Targets with no "
        "result yet are not counted as met or not met.",
        money=False,
    )
    return {**ref, "name": "GC InfoBase, results indicators"}


def program_table(db, picked):
    if not picked:
        return None
    source, year, _ = picked
    rows = []
    reasons = not_programs(db)
    for row in db.rows("program_year", {"source": source, "fiscal_year": year["fiscal_year"]}):
        budget, actual = row["budget"], row["actual"]
        reason = reasons.get((row["level"], row["program"])) if (actual or 0) < 0 else None
        rows.append(
            {
                "organization": row["organization"],
                "program": row["program"],
                "sector": db.sectors.get(row["sector"]),
                "fiscal_year": year["fiscal_year"],
                "budget": cad(budget),
                "actual": cad(actual),
                "variance": share(actual - budget, budget)
                if actual is not None and budget and budget >= MIN_PLAN
                else None,
                **({"note": f"{reason}. Below zero: money taken off, not spent."} if reason else {}),
            }
        )
    return table(rows[:2000], [budget_ref(db, picked)], len(rows))


def not_programs(db):
    """{(level, program): why it is no program}, for lines that go by one name in every organization."""
    if not db.has("core.signal_exclusions"):
        return {}
    query = (
        "SELECT level, program, reason FROM core.signal_exclusions WHERE organization IS NULL ORDER BY ALL"
    )
    return {(level, program): reason for level, program, reason in db.con.execute(query).fetchall()}


def annual_accounts(db, level):
    """Yearly actual spending and revenue from one source of accounts."""
    basis = GOVERNMENTS[level].accounts
    source = BASES[basis].source if basis else None
    rows = db.rows("annual_accounts_totals", {"source": source}) if source else []
    if not rows:
        return None
    end = year_end(max(row["year_start"] for row in rows))
    years = [row["year_start"] for row in rows]
    without = missing_years([row["year_start"] for row in rows if row["revenue"] is not None], years)
    text = " ".join(
        filter(
            None,
            [
                REVENUE_WORDS.get(level),
                f"The files give no revenue for {without}." if without else None,
            ],
        )
    )
    lines = [
        ("spending", "Spending", level, {row["year_start"]: row["spending"] for row in rows}),
        ("revenue", "Revenue", level, {row["year_start"]: row["revenue"] for row in rows}),
    ]
    detail = db.rows("annual_accounts_rows", {"source": source})
    chart = time_series(
        lines,
        "year",
        "cad",
        [way_ref(db, basis, end, f"{text} {sp.real_caveat(db, level)}".strip())],
        db,
        breaks(source),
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
            [way_ref(db, basis, end, text)],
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
            db.ref(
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
        [db.ref(BY_TYPE, rows[0]["period_end"], extra="Before money departments earn themselves.")],
    )
    block["wholes"] = [whole(sum(row["amount"] for row in rows), rows[0]["fiscal_year"], "federal")]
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
            db.ref(
                sp.CITY,
                date(int(year), 12, 31),
                "The file does not show property tax on its own line. Charges between divisions are left out here.",
            )
        ],
    )
    block["wholes"] = [whole(sum(row["amount"] for row in rows), year, "toronto")]
    return titled(block, say.top_share(block, "the operating budget's money"))


def city_revenue(db):
    """All the City's income in its yearly return, with property tax on its own line."""
    rows = db.rows("toronto_revenue_actual")
    if not rows:
        return None
    year = rows[0]["fiscal_year"]
    names = {
        "Conditional grants": "Grants from Ontario and Ottawa",
        "Municipal Land Transfer Tax (City of Toronto Act,2006)": "Land transfer tax",
    }
    block = ranked(
        [bar(names.get(row["label"], row["label"]), cad(row["amount"])) for row in rows if row["amount"] > 0],
        "cad",
        year,
        [db.ref("legislatures.fir_toronto", rows[0]["period_end"], basis="city_revenue")],
    )
    block["wholes"] = [whole(rows[0]["whole"], year, "toronto")]
    return titled(block, say.top_share(block, "the City's revenue"))


def development_charges(db):
    rows = db.rows("development_charges")
    block = time_series(
        [
            (
                "development_charges",
                "Development charges",
                "toronto",
                {row["year_start"]: row["amount"] for row in rows},
            )
        ],
        "year",
        "cad",
        [db.ref("toronto.development_charges")],
    )
    text = "Developers paid the City {value} in development charges in {period}"
    return titled(block, say.year_on_year(block, "development_charges", text))


def outlook(db):
    """Ontario's own forecast for the year under way, which no other source covers yet."""
    if not db.has("raw.ontario_quarterly_finances"):
        return None
    rows = db.rows("ontario_outlook")
    year, quarter = rows[0]["fiscal_year"], rows[0]["quarter"]
    start = date(int(year[:4]), GOVERNMENTS["ontario"].first_month, 1)
    revised = period_end(date(start.year, 3 * quarter + 1, 1), "quarter")
    if db.newest("ontario.fao_spending") and db.newest("ontario.fao_spending") >= year_end(start):
        return None  # the year is over, and what was spent is known
    block = ranked(
        [
            bar(
                row["organization"], cad(row["outlook"]), remark=say.against_plan(row["outlook"], row["plan"])
            )
            for row in rows[: say.FULL_CHART]
        ],
        "cad",
        f"{year}, forecast after quarter {quarter}",
        [db.ref("ontario.quarterly_finances", revised)],
    )
    total, planned = (sum(row[column] for row in rows) for column in ("outlook", "plan"))
    block["wholes"] = [whole(total, year, "ontario")]
    return titled(block, say.outlook(total, planned, year))


def payees(db, level):
    rows = db.rows("payees", {"level": level})
    if not rows:
        return None
    found = db.con.execute(
        "SELECT source, max(period_end) FROM core.payments WHERE level = ? GROUP BY source ORDER BY source",
        [level],
    ).fetchall()
    # A government whose only named payments are to consultants publishes no general list.
    extra = (
        "Consultants only. The City does not publish all its payments."
        if [source for source, _ in found] == ["toronto.consulting"]
        else ""
    )
    refs = [db.ref(source, end, extra=extra) for source, end in found]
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


def health_history(db):
    """The longest line there is: what the province pays for health, with the forecasts marked."""
    rows = provincial_health(db)
    if not rows:
        return None
    forecasts = [row["year_start"] for row in rows if row["is_forecast"]]
    block = time_series(
        [("health", "Health", "ontario", {row["year_start"]: row["amount"] for row in rows})],
        "year",
        "cad",
        [db.ref("ontario.cihi_health", extra=sp.real_caveat(db, "ontario"))],
        db,
        partial_after=min(forecasts, default=None),
        partial_label="Forecast",
    )
    return titled(block, say.per_person_trend(block, "health", "Ontario's health spending", years=len(rows)))


NOTES = {
    "federal": [
        note(
            "Transfers",
            "Large amounts go to provinces and people. They count as federal spending here, and again as the "
            "province's spending on the Ontario page.",
        ),
    ],
    "ontario": [
        note(
            "Long-term care",
            "Offsets between the province and the bodies it funds are booked under “Other Programs” in some ministries, with "
            "negative amounts. Long-Term Care is the largest case, so it looks far under plan: read it together with Health.",
            "budget_vs_actual",
        ),
    ],
    "toronto": [
        note(
            "Do not add the operating and capital budgets",
            "Part of the operating budget is money set aside for capital projects, "
            "so adding the two would count it twice.",
            "spending_timeline",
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
    "city_revenue": {"toronto": city_revenue},
    "development_charges": {"toronto": development_charges},
    "outlook": {"ontario": outlook},
    "top_suppliers": {"ontario": top_suppliers},
    "provincial_health": {"ontario": health_history},
    "public_salaries": {"ontario": public_salaries},
    **finances.LEVEL_SECTIONS,
}
