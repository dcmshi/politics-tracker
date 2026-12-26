"""A government's result (revenue less spending) by two counts, and what is said of particular years of a source."""

import pytest

from export.config import BALANCE_GAPS, PERIOD_NOTES
from export.pages import finance_sections as finances
from export.sources import SOURCES
from tests.test_finance_sections import FEDERAL, PRICES, Exported, line, reference

MONTHLY = "federal.fiscal_monitor"
MINISTRIES = "ontario.ministry_statements"


@pytest.fixture
def page(tmp_path, run_export):
    return Exported(tmp_path / "test.duckdb", run_export)


def months(year, revenue, programs, interest, count=12):
    """Monthly federal accounts of a year, in billions for the whole year."""
    lines = (
        ("Revenues", "revenue", revenue),
        ("Program expenses", "actual", programs),
        ("Public debt charges", "actual", interest),
    )
    return [
        "INSERT INTO core.spending (level, source, period_start, period_end, grain, category, measure, amount) "
        f"SELECT 'federal', '{MONTHLY}', m::DATE, last_day(m::DATE), 'month', '{category}', '{measure}', {amount * 1e9 / 12} "
        f"FROM range(DATE '{year}-04-01', DATE '{year}-04-01' + to_months({count}), INTERVAL 1 MONTH) t(m)"
        for category, measure, amount in lines
    ]  # fmt: skip


def year_of(level, source, year, category, measure, amount):
    return (
        "INSERT INTO core.spending (level, source, period_start, period_end, grain, category, sector, measure, amount) VALUES "
        f"('{level}', '{source}', DATE '{year}-04-01', DATE '{year + 1}-03-31', 'year', '{category}', "
        f"{"'Debt charges'" if category == 'Interest' else 'NULL'}, '{measure}', {amount * 1e9})"
    )


# --- The federal result ------------------------------------------------------------------------


@pytest.fixture
def federal():
    return [
        *reference(2023, 450, 500, 45, 500, 400),  # -50 in the final accounts
        *months(2023, 440, 440, 45),  # -45
        *reference(2024, 500, 540, 50, 500, 400),  # -40
        *months(2024, 480, 480, 50),  # -50
        *reference(2025, 520, 560, 53, 500, 400),  # -40
        *months(2025, 500, 502, 54),  # -56
        *months(2026, 250, 260, 30, count=6),
    ]


def test_the_monthly_result_is_set_beside_the_final_one(page, federal):
    found = page("federal_finances", PRICES, *federal)
    stat = found["stats"][0]
    assert (stat["label"], stat["value"], stat["period_label"]) == (
        "Revenue minus spending",
        -40e9,
        "2025-26",
    )
    assert stat["prior_value"] is None  # a wider gap would read as growth
    result = next(row for row in found["differences"] if row["subject"] == "Federal revenue less spending")
    assert result["about"] == "whole_accounts"
    assert [(row["amount"], row["here"]) for row in result["rows"]] == [(-40e9, True), (-56e9, False)]
    steps = result["steps"]
    assert (steps["from"], steps["to"]) == (-56e9, -40e9)
    assert steps["parts"] == [
        {"label": "Revenue", "amount": 20e9},
        {"label": "More program spending", "amount": -5e9},  # the audited total is higher, not lower
        {"label": "Less interest on debt", "amount": 1e9},
    ]
    assert steps["note"] == "Below zero makes the result worse."
    assert sum(part["amount"] for part in steps["parts"]) == steps["to"] - steps["from"]
    assert result["why"] == BALANCE_GAPS["federal"].why and result["source"]["url"].startswith("https://")


def spending_in_total(found, about):
    (row,) = [
        row
        for row in found["differences"]
        if (row["about"], row["subject"]) == (about, "Federal spending in total")
    ]
    return row


def test_the_headline_total_is_set_beside_the_audited_one(page, federal):
    """The monthly total stays the headline. Beside it: the audited total, what takes one to the other, and why."""
    found = page("federal", PRICES, *federal)
    assert (found["stats"][0]["key"], found["stats"][0]["value"]) == ("spending", 556e9)
    beside = spending_in_total(found, "annual_spending")
    assert [(row["amount"], row["here"]) for row in beside["rows"]] == [(556e9, True), (560e9, False)]
    # More spending is above zero here, though the same step is below zero in the result.
    assert beside["steps"] == {
        "from": 556e9,
        "to": 560e9,
        "parts": [
            {"label": "More program spending", "amount": 5e9},
            {"label": "Less interest on debt", "amount": -1e9},
        ],
        "note": None,
    }
    assert beside["why"] == BALANCE_GAPS["federal"].why_spending and beside["source"]["url"].startswith(
        "https://"
    )
    # The same is said where the audited total is the one used.
    final = spending_in_total(page("federal_finances"), "whole_accounts")
    assert [(row["amount"], row["here"]) for row in final["rows"]] == [(560e9, True), (556e9, False)]
    assert (final["steps"], final["why"]) == (beside["steps"], beside["why"])


def test_a_year_corrected_later_is_not_put_down_to_the_year_end(page):
    early = [*reference(2016, 290, 310, 21, 500, 400), *months(2016, 290, 288, 24)]
    beside = spending_in_total(page("federal", PRICES, *early), "annual_spending")
    assert len(beside["rows"]) == 2 and not {"steps", "why", "source"} & set(beside)


def test_a_year_without_final_accounts_has_no_steps(page, federal):
    """The newest years of the two counts are not the same one."""
    beside = spending_in_total(
        page("federal", PRICES, *federal, *months(2026, 510, 520, 55)), "annual_spending"
    )
    assert [row["period_label"] for row in beside["rows"]] == ["2026-27", "2025-26"]
    assert "steps" not in beside


def test_every_year_shows_how_its_result_changed(page, federal):
    block = page("federal_finances", *federal)["balance_changes"]
    # A year that is not over has no result to compare.
    assert [(row["fiscal_year"], row["monthly"], row["final"], row["change"]) for row in block["rows"]] == [
        ("2023-24", -45e9, -50e9, -5e9),
        ("2024-25", -50e9, -40e9, 10e9),
        ("2025-26", -56e9, -40e9, 16e9),
    ]
    for row in block["rows"]:
        assert row["revenue"] - row["program_spending"] - row["interest"] == row["change"]
    assert block["headline"] == (
        "The final accounts for 2025-26 put the federal deficit $16 billion smaller than the monthly ones; since 2023-24 the usual change is "
        "$10 billion, up or down"
    )


def test_years_corrected_later_are_marked_and_left_out_of_the_usual_change(page, federal):
    early = [*reference(2016, 290, 310, 21, 500, 400), *months(2016, 290, 288, 24)]
    found = page("federal_finances", *early, *federal)
    block = found["balance_changes"]
    assert [row["restated"] for row in block["rows"]] == [True, False, False, False]
    assert "since 2023-24" in block["headline"]
    (note,) = [note for note in found["notes"] if note["about"] == "balance_changes"]
    assert note["title"] == "Accounts corrected later" and note["source"]["url"].startswith("https://")


def test_the_overview_gives_both_results_and_says_which_is_final(page, federal):
    found = page("overview", *federal)
    block = found["federal_balance"]
    rows = {row["fiscal_year"]: row for row in block["rows"]}
    newest = rows["2025-26"]
    assert (newest["spending"], newest["final_spending"]) == (556e9, 560e9)
    assert (newest["balance"], newest["final_balance"]) == (-56e9, -40e9)
    assert (rows["2026-27"]["final_spending"], rows["2026-27"]["final_balance"]) == (None, None)
    assert block["headline"] == (
        "The federal government ended 2025-26 with a deficit of $40 billion in its final accounts; the monthly accounts, before year-end "
        "changes, had shown a deficit of $56 billion"
    )
    result = next(row for row in found["differences"] if row["about"] == "federal_balance")
    assert [row["here"] for row in result["rows"]] == [True, False] and result["rows"][0]["amount"] == -56e9


def test_the_result_is_a_headline_number_of_one_page_only(page, federal):
    spending = page("federal", *federal)
    assert {item["key"] for item in spending["stats"]} <= {"spending", "per_person"}
    # Wherever the monthly count is used, its name says that it is not final.
    basis = spending["stats"][0]["source"]["basis"]["label"]
    assert "unaudited" in basis and "before year-end changes" in basis


# --- Ontario's -----------------------------------------------------------------------------------


def test_ontarios_ministries_alone_do_not_give_its_deficit(page):
    report = "ontario_finances.annual_report"
    found = page(
        "ontario_finances",
        *(
            line("ontario", FEDERAL, "Ontario", 2025, item, amount * 1e9, is_total=True)
            for item, amount in (("Total revenues", 220), ("Total expenditures", 235), ("Debt charges", 15), ("Net debt", 450))
        ),
        *(
            line("ontario", report, "Revenue by source", 2025, item, amount * 1e9, detail=item)
            for item, amount in (
                ("Taxation", 150),
                ("Transfers from Government of Canada", 40),
                ("Income from Investment in Government Business Enterprises", 8),
                ("Fees, Donations and Other Revenues from Broader Public Sector Organizations", 12),
                ("Other", 10),
            )
        ),
        *(
            year_of("ontario", MINISTRIES, 2025, category, measure, amount)
            for category, measure, amount in (
                ("Taxation", "revenue", 150),
                ("Government of Canada", "revenue", 40),
                ("Income from government enterprises", "revenue", 5),
                ("Royalties", "revenue", 5),
                ("Grants", "actual", 215),
                ("Interest", "actual", 15),
            )
        ),
    )  # fmt: skip
    results = [row for row in found["differences"] if row["subject"] == "Ontario revenue less spending"]
    assert [(row["about"], row["rows"][0]["amount"]) for row in results] == [
        ("whole_accounts", -15e9),
        ("annual_accounts", -30e9),
    ]
    assert {part["label"]: part["amount"] for part in results[0]["steps"]["parts"]} == {
        "Hospitals’, schools’ and colleges’ own income": 12e9,
        "Fees, interest and other revenue": 5e9,
        "More program spending": -5e9,
        "Government businesses": 3e9,
    }
    # Its two spending totals are explained the same way as the federal ones, with a reason of their own.
    totals = [row for row in found["differences"] if row["subject"] == "Ontario spending in total"]
    assert totals and all(row["why"] == BALANCE_GAPS["ontario"].why_spending for row in totals)
    assert totals[0]["steps"]["parts"] == [{"label": "More program spending", "amount": 5e9}]


# --- Particular years -----------------------------------------------------------------------------


def boards(plan, spent, extra, *, year=2023, name="North", earlier=0):
    """One board's year: what it planned and spent, and what it took in above its plan."""
    lines = [
        ("Total Expense Category", "budget", plan),
        ("Total Expense Category", "actual", spent),
        ("Total Revenue Category", "budget", plan),
        ("Total Revenue Category", "actual", plan + extra),
        ("Annual Surplus (Deficit)", "actual", plan + extra - spent),
        *([("Grants for earlier years", "actual", earlier)] if earlier else []),
    ]
    return [
        line(
            "ontario",
            finances.BOARDS,
            "Statement of operations",
            year,
            item,
            amount,
            organization=name,
            measure=measure,
            first=9,
        )
        for item, measure, amount in lines
    ]


def test_school_boards_extra_spending_is_set_beside_extra_revenue(page):
    ontario = page(
        "ontario",
        *boards(100e6, 116e6, 15e6, earlier=9e6),
        *boards(200e6, 230e6, 32e6, name="South"),
        *boards(210e6, 215e6, 4e6, name="South", year=2024),
    )
    block = ontario["school_boards"]["funded"]
    assert {row["key"]: [value for _, value in row["points"]] for row in block["nominal"]} == {
        "spending": [46e6, 5e6],
        "revenue": [47e6, 4e6],
    }
    assert (
        block["headline"]
        == "School boards were furthest over plan in 2023-24: they spent $46 million more than planned and took in $47 million more"
    )
    note = next(note for note in ontario["notes"] if note["about"] == "school_boards.funded")
    assert note["text"].endswith(
        "All 2 boards were 5% or more over plan that year. Together they spent $46 million more than planned and took in $47 million more, of which "
        "$9 million was grants for earlier years."
    )
    rows = page.files["ontario/school_boards"]["rows"]
    assert [row["revenue_difference"] for row in rows] == [4e6, 15e6, 32e6]


def test_a_board_keeps_its_years_and_says_what_was_not_covered(page):
    sectors = "CREATE OR REPLACE TABLE core.sectors AS SELECT * FROM (VALUES ('Education', 1)) t(sector, sort_order)"
    listed = """INSERT INTO core.organization_names (level, published_name, name_key, organization_id, relation) VALUES
        ('federal', 'Department of Benefits', 'benefits', '7', 'same')"""
    from ingest import accountability

    flags = page(
        "flags",
        accountability.TABLES,
        listed,
        sectors,
        *boards(100e6, 106e6, 6e6, year=2022),
        *boards(100e6, 116e6, 15e6, year=2023),
        *boards(100e6, 110e6, 4e6, year=2024),
    )
    (signal,) = flags["signals"]
    (block,) = flags["initiatives"][0]["signals"]
    # The year most boards share still counts; it is explained.
    assert [year["fiscal_year"] for year in block["years"]] == ["2022-23", "2023-24", "2024-25"]
    (note,) = signal["period_notes"]
    assert (note["years"], note["title"]) == (["2023-24"], "Back pay in 2023–24")
    assert (block["metric"], block["amount"]) == (0.16, 32e6)
    assert block["other"] == {"metric": 0.06, "amount": 7e6}
    details = {case["years"][0]["fiscal_year"]: case["detail"] for case in block["cases"]}
    assert "ended the year short" in details["2024-25"] and "as much as it spent" in details["2022-23"]


def test_a_signal_without_such_a_year_has_no_note(page):
    from ingest import accountability

    listed = """INSERT INTO core.organization_names (level, published_name, name_key, organization_id, relation) VALUES
        ('federal', 'Department of Benefits', 'benefits', '7', 'same')"""
    years = [row for year in (2020, 2021, 2022) for row in boards(100e6, 106e6, 6e6, year=year)]
    (signal,) = page("flags", accountability.TABLES, listed, *years)["signals"]
    assert "period_notes" not in signal


def test_period_notes_are_about_a_source_and_cite_a_page():
    for source, notes in PERIOD_NOTES.items():
        assert source in SOURCES
        for note in notes:
            assert note.first <= note.last and note.source[1].startswith("https://")
