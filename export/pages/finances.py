"""federal_finances.json, ontario_finances.json and toronto_finances.json: what each government lives on, owes, owns and employs.

What it spends, on what and through whom is on its own page (export/pages/levels.py). Which page a
section belongs on is decided by the question a reader comes with: see "Two pages for each government" in web/README.md.
"""

from datetime import date

from export import headlines as say
from export.common import (
    answer,
    bar,
    breaks,
    cad,
    compared_stat,
    missing_years,
    ranked,
    share,
    time_series,
    titled,
    whole,
    year_end,
    year_label,
)
from export.config import GOVERNMENTS
from export.counts import BASIS_OF, DEBT, chart_in, difference, explain, result_difference, way_ref
from export.pages import finance_sections as finances
from export.pages import spending as sp
from export.pages.levels import notes_about, sections_of
from export.pages.salaries import public_salaries
from export.sources import BASES

# What the revenue line holds, where spending is not all it is for.
REVENUE_WORDS = {
    "toronto": "Revenue includes grants and charges meant for building projects, so revenue above spending is not spare cash."
}


def finances_page(db, level):
    """Every section of the page. One with no data for this government is null."""
    page = sections_of(db, level, SECTIONS)
    first = page["whole_accounts"] or (page["city_finances"] or {}).get("debt") or page["annual_accounts"]
    page = {**answer(first), "level": level, "stats": stats(db, level), **page}
    return {
        **page,
        "differences": results_elsewhere(db, level, page)
        + explain(db, page, {field: (level,) for field in page if field not in finances.NOT_ALL_SPENDING})
        + interest_elsewhere(db, level, page["debt"]),
        "notes": notes_about(db, level, page),
    }


def results_elsewhere(db, level, page):
    """What the government's result is by the other count, beside each chart of what came in and what was spent."""
    found = []
    for about in ("whole_accounts", "annual_accounts"):
        if chart := chart_in(page[about]):
            here = BASIS_OF[chart["sources"][0]["basis"]["label"]]
            found.append(result_difference(db, level, about, here))
    return [row for row in found if row]


def interest_elsewhere(db, level, debt):
    """The interest the government's own page counts another way."""
    found = difference(db, level, "debt.interest", "audited_accounts", sector=DEBT) if debt else None
    return [found] if found else []


# --- Headline numbers ---------------------------------------------------------


def stats(db, level):
    return city_stats(db) if level == "toronto" else accounts_stats(db, level)


def accounts_stats(db, level):
    """The year's result, what is owed, what it costs, and how much of the revenue that takes, from one set of accounts."""
    if level not in finances.LINES:
        return []
    found, _ = finances.accounts(db, level)

    def ref(end):
        return db.ref(finances.ACCOUNTS, end)

    results = {
        day: earned - found["spending"][day]
        for day, earned in found["revenue"].items()
        if day in found["spending"]
    }
    result = compared_stat("balance", "Revenue minus spending", "cad", results, ref)
    return [
        # A change in a gap reads as growth when the gap widens, so none is shown.
        *({**item, "prior_value": None, "prior_label": None} for item in result),
        *compared_stat(
            "net_debt", "Net debt", "cad", found["debt"], ref, lambda day: f"March 31, {day.year + 1}"
        ),
        *compared_stat("interest", "Interest on debt", "cad", found["interest"], ref),
        *compared_stat(
            "interest_to_revenue",
            "Interest as a share of revenue",
            "percent",
            finances.ratio(found["interest"], found["revenue"]),
            ref,
            convert=share,
            wholes=lambda day: [whole(found["revenue"][day], f"revenue in {year_label(day)}", level)],
        ),
    ]


def city_stats(db):
    taxes, debt = "city_finances.property_tax", "city_finances.debt"
    levied = [row for row in finances.lines(db, taxes) if row["is_total"] and row["detail"] == "City"]
    owed = finances.lines(db, debt, "Net long-term debt")
    return [
        *compared_stat(
            "tax_levy",
            "Property tax billed for the City",
            "cad",
            finances.by_year(levied, "Total"),
            lambda end: db.ref(taxes, end),
        ),
        *compared_stat(
            "net_debt",
            "Net long-term debt",
            "cad",
            finances.by_year(owed, "Total"),
            lambda end: db.ref(debt, end),
            lambda day: f"December 31, {day.year}",
        ),
    ]


# --- Money in and out -----------------------------------------------------------


def accounts_text(level, rows):
    """What to know of the revenue in those accounts."""
    without = missing_years(
        [row["year_start"] for row in rows if row["revenue"] is not None], [row["year_start"] for row in rows]
    )
    gap = f"The files give no revenue for {without}." if without else None
    return " ".join(filter(None, [REVENUE_WORDS.get(level), gap]))


def annual_accounts(db, level):
    """Yearly actual spending and revenue from one source of accounts."""
    basis = GOVERNMENTS[level].accounts
    if not basis:
        return None
    source = BASES[basis].source
    rows = db.rows("annual_accounts_totals", {"source": source})
    if not rows:
        return None
    lines = [
        ("spending", "Spending", level, {row["year_start"]: row["spending"] for row in rows}),
        ("revenue", "Revenue", level, {row["year_start"]: row["revenue"] for row in rows}),
    ]
    end = year_end(max(row["year_start"] for row in rows))
    method = f"{accounts_text(level, rows)} {sp.real_caveat(db, level)}".strip()
    chart = time_series(lines, "year", "cad", [way_ref(db, basis, end, method)], db, breaks(source))
    return titled(
        chart,
        say.year_on_year(
            chart, "spending", f"{GOVERNMENTS[level].name} spending was {{value}} in {{period}}"
        ),
    )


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


# {page field: {level: builder}}, in the order of the page.
SECTIONS = {
    "annual_accounts": {level: lambda db, level=level: annual_accounts(db, level) for level in GOVERNMENTS},
    "city_revenue": {"toronto": city_revenue},
    "revenue_sources": {"toronto": revenue_sources},
    "development_charges": {"toronto": development_charges},
    "public_salaries": {"ontario": public_salaries},
    **finances.FINANCES,
}
