"""Sections about whole governments' finances, exported from small made-up databases."""

from datetime import date
from pathlib import Path

import pytest

from export import headlines as say
from export import site
from export.common import time_series
from export.config import BREAKS, LEVELS, MIN_SESSIONS
from export.pages import finance_sections as finances
from export.pages import finances as finances_page
from export.pages import levels
from export.signals import SIGNALS
from export.sources import SOURCES
from ingest import accountability
from ingest.common import connect

COMPONENTS = Path(__file__).parents[1] / "web" / "src" / "lib" / "components"
FEDERAL = "government_finances.reference_tables"
LOADED = "INSERT INTO core.load_log VALUES ('example', 'core.finances', 0, TIMESTAMP '2026-12-01')"
PRICES = """
    INSERT INTO core.reference_series
    SELECT series, place, day::DATE, CASE series WHEN 'cpi' THEN 100 ELSE 1000 END, 'reference.cpi', 'x'
    FROM range(DATE '1980-01-01', DATE '2026-04-01', INTERVAL 1 MONTH) AS t(day),
        (VALUES ('cpi', 'Toronto'), ('cpi', 'Canada'), ('cpi', 'Ontario'), ('population', 'Toronto (city)'),
            ('population', 'Canada'), ('population', 'Ontario')) AS s(series, place)"""


def line(level, source, statement, year, item, amount, **other):
    """SQL for one row of core.finances. ``first`` is the month a year starts in."""
    first = other.get("first", 1 if level == "toronto" else 4)
    label = str(year) if first == 1 else f"{year}-{(year + 1) % 100:02d}"
    texts = {
        "level": level,
        "source": source,
        "fiscal_year": label,
        "grain": "year",
        "organization": other.get("organization"),
        "statement": statement,
        "item": item,
        "detail": other.get("detail"),
        "kind": other.get("kind", "flow"),
        "measure": other.get("measure", "actual"),
        "basis": SOURCES[source]["basis"],
    }
    values = {
        key: "NULL" if text is None else "'" + text.replace("'", "''") + "'" for key, text in texts.items()
    }
    start = f"DATE '{year}-{first:02d}-01'"
    values |= {
        "period_start": start,
        "period_end": f"({start} + INTERVAL 1 YEAR - INTERVAL 1 DAY)::DATE",
        "is_total": str(other.get("is_total", False)),
        "amount": str(amount),
    }
    return f"INSERT INTO core.finances ({', '.join(values)}) VALUES ({', '.join(values.values())})"


class Exported:
    """Fills a database with SQL and exports one page. ``files`` holds the lists exported with it."""

    def __init__(self, path, run_export):
        self.path, self.run_export, self.files = path, run_export, {}

    def __call__(self, name, *statements):
        con = connect(self.path)
        for statement in (LOADED, *statements):
            con.execute(statement)
        con.close()
        _, self.files = self.run_export("--only", name)
        return self.files[name]


@pytest.fixture
def page(tmp_path, run_export):
    return Exported(tmp_path / "test.duckdb", run_export)


# --- Debt, interest and revenue ---------------------------------------------------------------


def reference(year, revenue, spending, interest, debt, deficit):
    """One federal year of Finance Canada's tables. Revenue is income tax and a line below zero."""
    owed = "Total liabilities, net debt and the accumulated deficit"
    rows = [
        ("Revenues", "Personal income tax", revenue - 9, {}),
        ("Revenues", "Other revenues", 10, {}),
        ("Revenues", "Pollution pricing proceeds to be returned to Canadians", -1, {}),
        ("Revenues", "Total revenues", revenue, {"is_total": True}),
        ("Expenses", "Major transfers to persons", spending - interest - 40, {}),
        ("Expenses", "Direct program expenses", 40, {}),
        ("Expenses", "Public debt charges", interest, {}),
        ("Expenses", "Total expenses", spending, {"is_total": True}),
        ("Direct program expenses", "Other transfer payments", 30, {}),
        ("Direct program expenses", "Other direct program expenses", 10, {}),
        ("Direct program expenses", "Total", 40, {"is_total": True}),
        (owed, "Accumulated deficit", deficit, {"is_total": True, "kind": "balance"}),
        *([(owed, "Net debt", debt, {"is_total": True, "kind": "balance"})] if debt else []),
    ]
    return [
        line("federal", FEDERAL, statement, year, item, amount * 1e9, **other)
        for statement, item, amount, other in rows
    ]


YEARS = [
    row
    for year in range(1981, 2026)
    for row in reference(year, 200, 250, 20 if year < 2025 else 30, 500 if year >= 1983 else None, 400)
]


def test_debt_is_cut_where_the_accounts_changed(page):
    debt = page("federal_finances", PRICES, *YEARS)["debt"]
    assert [event["date"] for event in debt["owed"]["events"]] == ["1983-04-01"]
    lines = {row["key"]: row["points"] for row in debt["owed"]["nominal"]}
    assert lines["net_debt"][0] == ["1983-04-01", 500e9]  # not published before, and not shown as nothing
    assert lines["accumulated_deficit"][0] == ["1981-04-01", 400e9]
    assert debt["owed"]["real_per_capita"][0]["points"][-1] == ["2025-04-01", 500e6]
    # What is held on a day and what is paid in a year are never in one chart.
    assert [row["key"] for row in debt["interest"]["nominal"]] == ["interest"]
    share = debt["interest_to_revenue"]
    assert share["unit"] == "percent" and share["nominal"][0]["points"][-1] == ["2025-04-01", 0.15]
    assert (
        share["headline"]
        == "Interest took 15% of federal revenue in 2025-26, against 10% in 2015-16, the highest since 1983-84"
    )
    assert debt["rates"] is None and debt["owed_to_revenue"] is None


def test_the_federal_flow_adds_up_on_both_sides(page):
    federal = page("federal_finances", *YEARS)
    flow = federal["money_flow"]
    into = {link["source"]: link["value"] for link in flow["links"] if link["target"] == "federal"}
    out = {link["target"]: link["value"] for link in flow["links"] if link["source"] == "federal"}
    assert sum(into.values()) == sum(out.values()) == 250e9 == flow["wholes"][0]["amount"]
    assert into["gap"] == 50e9
    # The line below zero is taken off another, and the direct programs give way to their two parts.
    assert (into["personal_income_tax"], into["other_revenues"]) == (191e9, 9e9)
    assert "direct_program_expenses" not in out and out["other_transfer_payments"] == 30e9
    assert "Borrowing" not in flow["headline"]
    kinds = {row["label"]: row["points"][-1][1] for row in federal["revenue_by_kind"]["nominal"]}
    assert sum(kinds.values()) == pytest.approx(1)


def test_the_audited_total_is_explained_beside_the_others(page):
    federal = page(
        "federal_finances",
        *YEARS,
        "INSERT INTO core.spending (level, source, fiscal_year, period_start, period_end, grain, organization, category, sector, measure, amount) "
        "SELECT 'federal', 'federal.fiscal_monitor', '2025-26', m::DATE, last_day(m::DATE), 'month', NULL, 'Program expenses', 'Other', 'actual', 20e9 "
        "FROM range(DATE '2025-04-01', DATE '2026-04-01', INTERVAL 1 MONTH) t(m)",
    )
    found = {row["about"]: row["rows"] for row in federal["differences"]}
    assert [row["amount"] for row in found["whole_accounts"]] == [250e9, 240e9]
    assert federal["answer"] == federal["whole_accounts"]["headline"]
    assert "debt" not in found and "revenue_by_kind" not in found  # they draw no total of spending


def test_ontario_lines_are_cut_only_where_they_changed(page):
    items = {"Total revenues": 100, "Total expenditures": 110, "Debt charges": 10, "Net debt": 200}
    ontario = page(
        "ontario_finances",
        *(
            line("ontario", FEDERAL, "Ontario", year, item, amount * 1e9)
            for year in range(1990, 2026)
            for item, amount in items.items()
        ),
    )
    debt = ontario["debt"]
    days = {
        name: [event["date"][:4] for event in debt[name]["events"]]
        for name in ("owed", "interest", "owed_to_revenue")
    }
    assert days == {
        "owed": ["1993", "2001", "2005"],
        "interest": ["1993", "2005", "2016"],
        "owed_to_revenue": ["1993", "2001", "2005", "2016"],
    }
    # Pensions were recounted in spending, not in revenue: that cut is on one line of the two.
    whole = {event["date"][:4]: event.get("series_key") for event in ontario["whole_accounts"]["events"]}
    assert whole == {"1993": None, "2001": "spending", "2005": None, "2016": None}
    assert debt["owed_to_gdp"] is None and ontario["money_flow"] is None


def test_every_break_names_a_government_and_lines_that_exist():
    for found in BREAKS[FEDERAL]:
        assert found.level in LEVELS
        assert set(found.items or ()) <= set(finances.LINES[found.level].values())


# --- Money not collected --------------------------------------------------------------------------


def test_owed_given_up_and_lost_are_three_counts(page):
    owed, gone, lost = finances.TAXES_OWED, finances.GIVEN_UP, finances.LOSSES
    money = "Losses of public money due to an offence, illegal act or accident"
    federal = page(
        "federal_finances",
        *(
            line("federal", owed, "Taxes receivable", 2025, age, 10e6, kind="balance")
            for age in finances.AGES
        ),
        line("federal", owed, "Taxes receivable", 2025, "Allowance", -4e6, kind="balance"),
        line(
            "federal",
            gone,
            "Debts",
            2025,
            "Write-off",
            5e6,
            organization="Agency (Adm. Activities)",
            detail="Act",
        ),
        line(
            "federal",
            gone,
            "Debts",
            2025,
            "Waiver",
            1e6,
            organization="Agency",
            detail="Other (Provide details)",
        ),
        # Losses of property are published from a year later than losses of money.
        line("federal", lost, money, 2024, "Loss", 9e6, organization="Agency", is_total=True),
        line("federal", lost, money, 2025, "Loss", 3e6, organization="Agency", is_total=True),
        line("federal", lost, money, 2025, "Recovered in the year", 2e6, organization="Agency"),
        line(
            "federal",
            lost,
            "Losses of public property",
            2025,
            "Loss",
            1e6,
            organization="Agency",
            detail="Accidental Loss",
            is_total=True,
        ),
    )
    block = federal["uncollected"]
    ages = {row["label"]: row["points"][-1][1] for row in block["taxes_owed"]["series"]}
    assert ages == {"Under 1 year": 10e6, "1 to 5 years": 40e6, "Over 5 years": 10e6}
    assert (
        "$4 million" in block["taxes_owed"]["sources"][0]["caveat"]
    )  # what is not expected back is said, not taken off
    assert block["taxes_owed"]["headline"].startswith(
        "$60 million in assessed federal taxes was unpaid on March 31, 2026; $10 million"
    )
    # The agency is one organization, whatever its suffix.
    assert [(row["label"], row["value"]) for row in block["written_off_by"]["rows"]] == [("Agency", 6e6)]
    # What was recovered is part of the loss, and a year without one of the kinds is not drawn as if it had none.
    assert {row["label"]: row["points"] for row in block["losses"]["series"]} == {
        "Public money": [["2025-04-01", 3e6]],
        "Property, by accident or damage": [["2025-04-01", 1e6]],
    }
    (newest, *_), older = (
        page.files["federal_finances/losses"]["rows"][:2],
        page.files["federal_finances/losses"]["rows"][-1],
    )
    assert (newest["amount"], newest["recovered"], newest["expected"]) == (3e6, 2e6, None)
    assert older["fiscal_year"] == "2024-25" and block["losses_rows"] == 3
    assert {row["law"] for row in page.files["federal_finances/written_off"]["rows"]} == {"Act", None}


def test_a_page_without_these_sources_leaves_the_sections_out(page):
    for level in LEVELS:
        for name, sections in ((level, finances.SPENDING), (f"{level}_finances", finances.FINANCES)):
            found = page(name)
            assert all(found[field] is None for field in sections)
            assert found["stats"] == [] and found["answer"] is None
            assert not [path for path in page.files if path.startswith(f"{name}/")]


def test_no_section_or_caution_is_on_both_pages_of_a_government():
    assert not set(levels.SECTIONS) & set(finances_page.SECTIONS)
    shown = set(levels.SECTIONS) | set(finances_page.SECTIONS)
    assert {row["about"] for rows in finances.NOTES.values() for row in rows} <= shown


# --- Tax measures and Crown corporations --------------------------------------------------------------


def test_tax_measures_have_no_total_and_leave_out_the_basic_system(page):
    def measure(name, group, year, amount, kind="estimate"):
        return line(
            "federal", finances.MEASURES, group, year, name, amount, measure=kind, first=1, is_total=True
        )

    block = page(
        "federal_finances",
        measure("Basic amount", finances.BASIC, 2024, 90e9),
        *(
            measure("Pension credit", "Tax expenditure", year, 1e9 * (year - 2020))
            for year in (2022, 2023, 2024)
        ),
        measure("Pension credit", "Tax expenditure", 2025, 9e9, "planned"),
        measure("Child benefit", "Refundable tax credit classified as transfer payment", 2024, 3e9),
        measure("Costs nothing", "Tax expenditure", 2024, 0),
    )["tax_measures"]
    assert [(row["label"], row["value"]) for row in block["largest"]["rows"]] == [
        ("Pension credit", 4e9),
        ("Child benefit", 3e9),
    ]
    assert block["largest"]["rows"][0]["note"] == "projected for 2025: $9 billion"
    assert block["largest"]["rows"][1]["note"] == "also counted as spending"
    assert not block["largest"].get("wholes")
    assert (
        block["over_time"]["partial_after"] == "2025-01-01"
        and block["over_time"]["partial_label"] == "Projection"
    )
    assert "to $4 billion in 2024" in block["over_time"]["headline"]  # never to a projection
    # Tax years are calendar years, whoever's tax it is.
    assert block["largest"]["sources"][0]["covers"] == "2022 to 2024"
    assert "Basic amount" in {row["measure"] for row in page.files["federal_finances/tax_measures"]["rows"]}


def test_crown_corporations_show_result_and_public_money(page):
    results = "Self-supporting Crown corporations: results"

    def corporation(name, earned, given, costs, income):
        rows = (
            ("Revenues", "Third parties", earned),
            ("Revenues", "Government, other", given),
            ("Expenses", "Third parties", costs),
        )
        return [
            *(
                line("federal", finances.CROWN, results, 2025, item, amount, organization=name, detail=detail)
                for item, detail, amount in rows
            ),
            line(
                "federal",
                finances.CROWN,
                results,
                2025,
                "Net income (loss)",
                income,
                organization=name,
                is_total=True,
            ),
        ]

    block = page(
        "federal_finances",
        *corporation("Post", 8e9, 1e9, 10e9, -1e9),
        *corporation("Mint", 3e9, 0, 2e9, 1e9),
        *corporation("Consolidation adjustments", 0, -9e9, 1, -9e9),
    )["crown_corporations"]
    assert [(row["label"], row["note"]) for row in block["largest"]["rows"]] == [
        ("Post", "net loss $1 billion; $1 billion from government bodies"),
        ("Mint", "net income $1 billion"),
    ]
    assert (
        block["results"]["headline"]
        == "1 of 2 federal Crown corporations ended 2025-26 with a loss; the largest was $1 billion, at Post"
    )


# --- Signals: one case that raises each, and one just under ---------------------------------------------------


@pytest.fixture
def raised(page):
    """{name: its block} of what raises one signal in a made-up database."""

    def build(signal, *statements):
        # Without a list of organizations no signal is worked out.
        listed = """INSERT INTO core.organization_names (level, published_name, name_key, organization_id, relation) VALUES
            ('federal', 'Department of Benefits', 'benefits', '7', 'same'), ('federal', 'Benefits', 'benefits', '7', 'same')"""
        flags = page("flags", accountability.TABLES, listed, *statements)
        return {
            row["organization"]: {**block, "row": row}
            for row in flags["initiatives"] or []
            for block in row["signals"]
            if block["signal"] == signal
        }

    return build


def test_a_board_is_raised_at_five_percent_in_three_of_six_years(raised):
    def board(name, *over):
        """Spending above a plan of $100 million, by year from 2019-20."""
        return [
            line("ontario", finances.BOARDS, "Operations", 2019 + i, "Total Expense Category", amount, organization=name, measure=kind, first=9)
            for i, share in enumerate(over)
            for kind, amount in (("budget", 100e6), ("actual", 100e6 * (1 + share)))
        ]  # fmt: skip

    found = raised(
        "boards_over_plan",
        "CREATE OR REPLACE TABLE core.sectors AS SELECT * FROM (VALUES ('Education', 1)) t(sector, sort_order)",
        *board("Raised", 0, 0.05, 0.05, 0, 0, 0.12),
        *board("Just under", 0, 0.049, 0.05, 0, 0, 0.12),
        *board("Two years", 0.2, 0, 0, 0, 0, 0.2),
    )
    assert set(found) == {"Raised"}
    block = found["Raised"]
    assert [year["fiscal_year"] for year in block["years"]] == ["2020-21", "2021-22", "2024-25"]
    assert (block["metric"], block["amount"]) == (0.12, 22e6)
    assert (block["row"]["sector"], block["row"]["organization_id"]) == ("education", None)
    # How many of the others were as far over is said for each year.
    assert {case["years"][0]["fiscal_year"]: case["detail"][:6] for case in block["cases"]} == {
        "2020-21": "0 of 2",
        "2021-22": "1 of 2",
        "2024-25": "2 of 2",
    }


def test_a_crown_corporation_is_not_raised_for_living_on_public_money(raised):
    def results(name, *years, own=True):
        """(earned from others, from the government, costs) by year from 2021-22."""
        kind = "Self-supporting Crown corporations" if own else "Crown corporations that depend on Parliament"
        rows = []
        for i, (earned, given, costs) in enumerate(years):
            for item, detail, amount in (
                ("Revenues", "Third parties", earned),
                (
                    "Revenues",
                    "Government, Crown corporations and other entities, Financial assistance",
                    given,
                ),
                ("Expenses", "Third parties", costs),
                ("Net income (loss)", None, earned + given - costs),
            ):
                rows.append(line("federal", finances.CROWN, f"{kind}: results", 2021 + i, item, amount * 1e6, organization=name, detail=detail))  # fmt: skip
        return rows

    even, loss, less = (100, 0, 100), (100, 0, 111), (100, 0, 110)
    found = raised(
        "crown_losses",
        *results("Post", loss, even, loss, even, loss),
        *results("Exactly ten million", less, less, less, less, less),
        *results("Two losses", loss, loss, even, even, even),
        *results("Museum", *[(1, 99, 100)] * 5, own=False),  # its costs are 99% public money
        *results("Broadcaster", *[(50, 100, 170)] * 5, own=False),
    )
    assert set(found) == {"Post", "Broadcaster"}
    assert (found["Post"]["amount"], found["Post"]["metric"]) == (33e6, 0.0991)
    (case,) = found["Broadcaster"]["cases"]
    assert case["name"] == "Depends on money from Parliament" and "after $500 million from" in case["detail"]
    assert found["Post"]["cases"][0]["name"] == "Meant to pay its own way"


def test_debt_given_up_is_held_against_the_usual_year(raised):
    def given_up(name, *millions, action="Write-off"):
        return [
            line("federal", finances.GIVEN_UP, "Debts", 2015 + i, action, amount * 1e6, organization=name, detail="Act")
            for i, amount in enumerate(millions)
        ]  # fmt: skip

    found = raised(
        "debts_given_up",
        *given_up("Department of Benefits", 30, 30, 30, 30, 30, 30),
        line("federal", finances.GIVEN_UP, "Debts", 2025, "Write-off", 40e6, organization="Benefits", detail="Act"),
        line("federal", finances.GIVEN_UP, "Debts", 2025, "Forgiveness", 20e6, organization="Benefits", detail="Other (Provide details)"),
        *given_up("Under twice", *[30] * 10, 59),
        *given_up("Under fifty million", *[1] * 10, 49),
        *given_up("Long ago", 100, *[1] * 10),
        *given_up("Too few years", 1, 1, 1, 1, 90),
    )  # fmt: skip
    assert set(found) == {"7"}  # one organization under both its names
    block = found["7"]
    assert [(year["fiscal_year"], year["metric"], year["base_amount"]) for year in block["years"]] == [
        ("2025-26", 2.0, 30e6)
    ]
    assert [(case["name"], case["detail"], case["amount"]) for case in block["cases"]] == [
        ("Written off", "Act", 40e6),
        ("Forgiven", None, 20e6),
    ]


def test_interest_must_take_more_three_years_in_a_row(raised):
    def shares(level, statement, *percents):
        names = finances.LINES[level]
        return [
            line(level, FEDERAL, statement if level == "ontario" else group, 2026 - len(percents) + i, item, amount)
            for i, percent in enumerate(percents)
            for group, item, amount in (
                ("Expenses", names["interest"], percent * 1e9),
                ("Revenues", names["revenue"], 100e9),
            )
        ]  # fmt: skip

    found = raised(
        "interest_share",
        *shares("federal", None, 5, 6, 7, 9, 8),
        *shares("ontario", "Ontario", 5, 6, 7, 7, 8),
        # The same line in another statement is not counted twice.
        line("federal", FEDERAL, "Total expenses and debt", 2024, "Public debt charges", 9e9),
    )
    assert set(found) == {"Federal government"}
    block = found["Federal government"]
    assert [(year["fiscal_year"], year["metric"], year["amount"]) for year in block["years"]] == [
        ("2024-25", 0.04, 4e9)
    ]
    assert (block["row"]["id"], block["row"]["organization_id"]) == ("federal", None)


def test_signals_lead_to_sections_that_exist():
    pages = {page.path for page in site.PAGES.values()}
    source = "".join(path.read_text(encoding="utf-8") for path in COMPONENTS.glob("*.svelte"))
    for signal in SIGNALS:
        if signal.section:
            path, title = signal.section
            assert {path.format(level=run.params.get("level", "federal")) for run in signal.runs} <= pages
            assert f'<Section title="{title}"' in source


# --- Ontario and Toronto ---------------------------------------------------------------------------------


def test_school_boards_compare_a_plan_with_the_same_year(page):
    def board(name, year, plan, spent):
        return [
            line(
                "ontario",
                finances.BOARDS,
                "Statement of operations",
                year,
                "Total Expense Category",
                amount,
                organization=name,
                measure=kind,
                first=9,
                is_total=True,
            )
            for kind, amount in (("budget", plan), ("actual", spent))
        ]

    block = page(
        "ontario",
        *board("North", 2023, 90e6, 100e6),
        *board("North", 2024, 100e6, 110e6),
        *board("South", 2024, 300e6, 290e6),
    )["school_boards"]
    assert (
        block["total"]["headline"]
        == "Ontario's 2 school boards spent $400 million in 2024-25, about as planned"
    )
    assert [(row["label"], row["budget"], row["actual"]) for row in block["largest"]["rows"]] == [
        ("South", 300e6, 290e6),
        ("North", 100e6, 110e6),
    ]
    assert (
        block["largest"]["headline"] == "1 of the 2 largest school boards came in above the plan for 2024-25"
    )
    assert block["total"]["sources"][0]["covers"] == "2023-24 to 2024-25"  # school years, not the Province's
    rows = page.files["ontario/school_boards"]["rows"]
    assert (rows[0]["board"], rows[0]["difference"], rows[0]["gap_share"]) == ("North", 10e6, 0.1)


def test_social_assistance_needs_all_twelve_months(page):
    block = page(
        "ontario",
        """INSERT INTO core.counts (level, source, period_start, period_end, grain, item, unit, is_total, value)
           SELECT 'ontario', 'ontario_finances.social_assistance', m::DATE, last_day(m::DATE), 'month', 'Social assistance', 'cases', false,
               CASE WHEN m < DATE '2025-04-01' THEN 1000 ELSE 2000 END
           FROM range(DATE '2024-04-01', DATE '2025-10-01', INTERVAL 1 MONTH) t(m)""",
    )["social_assistance"]
    assert block["unit"] == "count" and block["real_per_capita"] is None
    assert block["nominal"][0]["points"] == [["2024-04-01", 1000]]


def test_city_debt_and_reserves_are_balances_that_match_their_totals(page):
    debt, reserves = "city_finances.debt", "city_finances.reserves"
    held = {"kind": "balance"}
    block = page(
        "toronto_finances",
        PRICES,
        line(
            "toronto",
            "city_finances.property_tax",
            "Property tax by class",
            2025,
            "Residential",
            60e6,
            detail="City",
        ),
        line(
            "toronto",
            "city_finances.property_tax",
            "Property tax by class",
            2025,
            "Commercial",
            40e6,
            detail="City",
        ),
        line(
            "toronto",
            "city_finances.property_tax",
            "Property tax by class",
            2025,
            "Total",
            100e6,
            detail="City",
            is_total=True,
        ),
        line("toronto", debt, "Net long-term debt", 2025, "Transportation services : Transit", 30e6, **held),
        line("toronto", debt, "Net long-term debt", 2025, "Parks", 70e6, **held),
        line("toronto", debt, "Net long-term debt", 2025, "Total", 100e6, is_total=True, **held),
        line("toronto", debt, "Payments on long-term debt", 2025, "Interest", 5e6),
        *(
            line(
                "toronto",
                reserves,
                "Reserves",
                2025,
                "Balance, end of year",
                10e6,
                detail=kind,
                is_total=True,
                **held,
            )
            for kind in finances.HOLDINGS
        ),
        line(
            "toronto",
            reserves,
            "Reserves",
            2025,
            "Charges Receivable (Uncollected)",
            4e6,
            detail=finances.HOLDINGS[2],
            **held,
        ),
    )["city_finances"]
    assert (
        block["tax_by_class"]["headline"]
        == "Residential property made up 60% of the City’s property tax in 2025"
    )
    assert block["tax_levy"]["sources"][0]["basis"]["label"].startswith("property tax billed")
    assert [(row["label"], row["value"]) for row in block["debt_by_purpose"]["rows"]] == [
        ("Parks", 70e6),
        ("Transit", 30e6),
    ]
    assert block["debt"]["nominal"][0]["points"] == [["2025-01-01", 100e6]]
    assert block["reserves"]["headline"].startswith(
        "The City held $30 million in reserves at the end of 2025, $10 million"
    )
    assert "$4 million in development charges billed" in block["reserves"]["sources"][0]["caveat"]


# --- Every government together, and council -----------------------------------------------------------------


def test_governments_together_come_from_one_table(page):
    source, who = finances.TOGETHER, {"organization": "Consolidated Canadian general government"}
    rows = [
        line("all", source, "Government accounts", 2025, "Revenue", 90e9, first=4, is_total=True, **who),
        line("all", source, "Government accounts", 2025, "Expense", 100e9, first=4, is_total=True, **who),
        line(
            "all",
            source,
            "Government accounts",
            2025,
            "Net financial worth",
            -70e9,
            first=4,
            kind="balance",
            is_total=True,
            **who,
        ),
        # The year's change in the same line, and Ontario's own figure, are not the debt.
        line(
            "all",
            source,
            "Government accounts",
            2025,
            "Net financial worth",
            -9e9,
            first=4,
            is_total=True,
            **who,
        ),
        line(
            "ontario",
            source,
            "Government accounts",
            2025,
            "Revenue",
            20e9,
            organization="Ontario",
            is_total=True,
        ),
    ]
    overview = page("overview", *rows)
    accounts = overview["all_governments_accounts"]
    assert (
        accounts["headline"]
        == "All governments in Canada together took in $90 billion in 2025-26 and spent $100 billion, $10 billion more"
    )
    assert overview["all_governments_debt"]["nominal"][0]["points"] == [["2025-04-01", 70e9]]
    assert accounts["sources"][0]["covers"] is None  # one year, though it covers two governments


def test_attendance_names_nobody_but_in_order_of_name(page):
    def sessions(name, term, came, missed, body="City Council"):
        return (
            "INSERT INTO core.attendance (level, source, term, person_name, body, session_date, present) "
            f"SELECT 'toronto', 'city_finances.attendance', '{term}', '{name}', '{body}', DATE '{term[:4]}-12-01' + i::INTEGER, i < {came} "
            f"FROM range({came + missed}) t(i)"
        )

    politicians = page(
        "politicians",
        sessions("Zed Always", "2022-2026", 40, 0),
        sessions("Amy Often", "2022-2026", 30, 10),
        sessions("Bob Seldom", "2022-2026", 10, 30),
        sessions("Bob Seldom", "2022-2026", 3, 1, "Budget Committee"),
        sessions("Amy Often", "2026-2030", MIN_SESSIONS - 1, 0),
    )
    chart = politicians["attendance"]["by_term"]
    assert [(row["label"], row["value"]) for row in chart["rows"]] == [
        ("2022-2026", 0.75)
    ]  # the new term is too short
    assert (
        chart["headline"]
        == "Half of the members of Toronto council were at 75% or more of its sessions in the 2022-2026 term"
    )
    assert not any(name in str(politicians["attendance"]) for name in ("Zed", "Amy", "Bob"))
    rows = page.files["politicians/attendance"]["rows"]
    assert [(row["term"], row["name"]) for row in rows] == [
        ("2026-2030", "Amy Often"),
        ("2022-2026", "Amy Often"),
        ("2022-2026", "Bob Seldom"),
        ("2022-2026", "Zed Always"),
    ]
    assert rows[0]["council_share"] is None and rows[2]["council_share"] == 0.25
    assert (rows[2]["other_sessions"], rows[2]["other_attended"], rows[2]["other_share"]) == (4, 3, None)


# --- Sentences -------------------------------------------------------------------------------------------------


def percent_line(values, events=()):
    points = {date(2000 + place, 4, 1): value for place, value in enumerate(values)}
    return time_series([("x", "X", "federal", points)], "year", "percent", [], events=events)


def test_a_peak_is_looked_for_only_since_the_last_break():
    cut = {"date": "2003-04-01", "label": "", "text": "", "kind": "break"}
    text = say.share_and_peak(
        percent_line([0.9, 0.9, 0.9, 0.1, 0.3, 0.2], [cut]), "x", "Interest took {} of revenue"
    )
    assert (
        text
        == "Interest took 20% of revenue in 2005-06, against 10% in 2003-04. The highest since 2003-04 was 30%, in 2004-05"
    )
    assert say.share_and_peak(percent_line([0.1, 0.2]), "x", "{}") is None


def test_names_with_capitals_keep_them_inside_a_sentence():
    assert say.inside("GST, customs and other duties").startswith("GST")
    assert say.inside("Corporate income tax") == "corporate income tax"
