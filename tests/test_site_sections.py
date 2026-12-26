"""Chart sections of the site, exported from small made-up databases."""

import json
from datetime import date

import pytest

from export import headlines as say
from export.common import breaks, ranked, time_series, titled
from export.config import BREAKS, INCOMPLETE_BEFORE, SIGNAL_RULES, SIZE_BANDS
from export.signals import SIGNALS
from export.summaries import citation
from ingest import accountability
from ingest.common import connect


@pytest.fixture
def page(tmp_path, run_export):
    """Fill a database with SQL and export one page."""

    def build(name, *statements):
        con = connect(tmp_path / "test.duckdb")
        for statement in statements:
            con.execute(statement)
        con.close()
        _, pages = run_export("--only", name)
        return pages[name]

    return build


def yearly(values, first=2010, **options):
    """A yearly dollar line called "x" without per-person figures."""
    points = {date(first + i, 1, 1): value for i, value in enumerate(values)}
    block = time_series([("x", "X", "toronto", points)], "year", "cad", [], **options)
    return {**block, "real_per_capita": block["nominal"]}


# --- Contracts --------------------------------------------------------------------

# One contract a month for five fiscal years, then enough later months to close the last one.
CONTRACTS = """
    INSERT INTO core.contracts (level, source, contract_id, organization, vendor, contract_date, value,
                                original_value, procurement_method, number_of_bids)
    SELECT 'federal', 'federal.contracts', 'c' || i, 'Dept', 'Vendor ' || (i % 7),
        last_day((DATE '2019-04-01' + to_months(i::INTEGER))::DATE),
        CASE i % 4 WHEN 0 THEN 12000 WHEN 1 THEN 25000 WHEN 2 THEN 20e6 ELSE 150e6 END,
        CASE i % 4 WHEN 2 THEN 5e5 ELSE 12000 END,
        CASE WHEN i % 3 = 0 THEN 'non_competitive' ELSE 'competitive' END,
        CASE i % 5 WHEN 0 THEN NULL WHEN 1 THEN 0 ELSE i % 5 - 1 END
    FROM range(0, 72) t(i)
"""


def test_size_bands_cover_every_contract_once(page):
    bands = page(
        "contracts",
        CONTRACTS,
        "INSERT INTO core.contracts (level, source, contract_id, contract_date, value, procurement_method) VALUES "
        "('federal', 'federal.contracts', 'zero', '2022-05-01', 0, 'competitive'), "
        "('federal', 'federal.contracts', 'minus', '2022-05-01', -50, 'competitive')",
    )["size_bands"]
    rows = bands["rows"]
    assert len(rows) == len(SIZE_BANDS) + 1
    assert sum(row["contract_share"] for row in rows) == pytest.approx(1, abs=0.001)
    assert sum(row["value_share"] for row in rows) == pytest.approx(1, abs=0.001)
    # Five years of twelve; the records without a positive value are in no band.
    assert [row["contracts"] for row in rows] == [15, 15, 0, 0, 15, 15]
    assert rows[1]["label"] == "$25,000 to $100,000"  # exactly $25,000 is in the upper band
    assert all(row["non_competitive_value"] + row["advance_notice_value"] <= row["value"] for row in rows)
    assert bands["headline"].startswith("15 of 60 federal contracts hold 88% of the money")


def test_bids_keep_unstated_apart_and_in_order(page):
    bids = page("contracts", CONTRACTS)["bids_received"]
    assert [row["label"] for row in bids["rows"]] == [
        "One bid",
        "Two bids",
        "Three bids",
        "Four or more bids",
    ]
    assert bids["apart"]["label"] == "Number not stated"
    assert "do not state the number" in bids["headline"]


def test_contract_dollars_are_never_per_person(page):
    contracts = page("contracts", CONTRACTS)
    assert contracts["contracts_by_year"]["real_per_capita"] is None
    count, value = contracts["non_competitive_share_by_count"], contracts["non_competitive_share"]
    dates = [[point[0] for point in block["nominal"][0]["points"]] for block in (count, value)]
    assert dates[0] == dates[1]  # the two are drawn one above the other
    assert all(0 <= point[1] <= 1 for block in (count, value) for point in block["nominal"][0]["points"])


def test_growth_chart_matches_its_table(page):
    contracts = page("contracts", CONTRACTS)
    chart, table = contracts["growth_chart"], contracts["contract_growth"]
    assert [(row["start"], row["end"]) for row in chart["rows"]] == [
        (row["original_value"], row["value"]) for row in table["rows"][:20]
    ]
    assert chart["headline"].startswith(f"{table['total_rows']:,} federal contracts at least doubled")


# --- Programs of federal grants ------------------------------------------------------


PROGRAMS = """
    INSERT INTO core.grants (level, source, grant_id, organization, program, program_from, agreement_date, value) VALUES
        ('federal', 'federal.grants', '1', 'Veterans', 'Pensions', 'description', '2022-05-01', 40e6),
        ('federal', 'federal.grants', '2', 'Veterans', 'Pensions', NULL, '2023-05-01', 10e6),
        ('federal', 'federal.grants', '3', 'Heritage', 'Festivals', 'description', '2022-05-01', 5e6),
        ('federal', 'federal.grants', '4', 'Heritage', NULL, NULL, '2022-05-01', 70e6),
        ('federal', 'federal.grants', '5', 'Heritage', NULL, NULL, '2012-05-01', 1e6)
"""


def test_programs_read_from_the_description_are_ranked_and_counted_apart(page):
    contracts = page("contracts", CONTRACTS, PROGRAMS)
    programs = contracts["grants_by_program"]
    assert [(row["label"], row["value"]) for row in programs["rows"]] == [
        ("Pensions", 50e6),
        ("Festivals", 5e6),
    ]
    assert [tuple(row.values()) for row in programs["not_named"]] == [
        ("Not filled in", 70e6, None, "1 agreement")
    ]
    (note,) = [row for row in contracts["notes"] if row["about"] == "grants_by_program"]
    assert note["text"].startswith(
        "For 2 agreements, worth $45 million, the department left the program blank and it was read from the description; "
        "for 1 more, worth $70 million, the description names none."
    )


def test_the_caution_about_grants_counts_the_programs_of_every_year(page):
    loaded = "INSERT INTO core.load_log VALUES ('federal.grants', 'core.grants', 5, TIMESTAMP '2025-06-01')"
    (source,) = [
        row for row in page("about", PROGRAMS, loaded)["sources"] if row["source"] == "federal.grants"
    ]
    assert "for 2 more, worth $71 million, the description names none" in source["caveat"]


def test_nothing_is_said_of_descriptions_when_every_program_was_filled_in(page):
    contracts = page(
        "contracts",
        CONTRACTS,
        """INSERT INTO core.grants (level, source, grant_id, organization, program, agreement_date, value)
           VALUES ('federal', 'federal.grants', '1', 'Veterans', 'Pensions', '2022-05-01', 40e6)""",
    )
    assert "not_named" not in contracts["grants_by_program"]
    assert not [row for row in contracts["notes"] if row["about"] == "grants_by_program"]


# --- The central buying department's own list ----------------------------------------

# The day of the newest load, up to which records count.
LOADED = "INSERT INTO core.load_log VALUES ('example', 'core.contracts', 0, TIMESTAMP '2012-12-01')"
CENTRAL = """
    CREATE TABLE raw.canadabuys_contract_history AS
    SELECT * FROM (VALUES
        -- Awarded once and amended twice; the total is on every row. Counts once, in the first year.
        ('A/001', '000', DATE '2009-04-01', 100000.0, 'Paving Ltd.', 'Non-competitive'),
        ('A/001', '001', DATE '2009-04-01', 100000.0, 'Paving Ltd.', NULL),
        ('A/001', '002', DATE '2011-05-01', 100000.0, 'Paving Ltd.', 'Competitive - Open bidding'),
        ('B/001', '000', DATE '2009-06-01', 300000.0, 'Desks Inc', 'Competitive - Open bidding'),
        ('C/001', '000', DATE '2009-07-01', 300000.0, 'Desks Inc', 'Competitive - Traditional'),
        ('D/001', '000', DATE '2009-08-01', 300000.0, 'Desks Inc', 'Advance contract award notice'),
        ('E/001', '000', DATE '2009-09-01', 500000.0, 'Desks Inc', NULL),
        ('F/001', '000', DATE '2009-09-01', 10000.0, 'Desks Inc', 'Non-competitive'),  -- not above $10,000
        ('G/001', '003', NULL, 900000.0, 'Desks Inc', 'Non-competitive'),  -- no award date
        ('H/001', '000', DATE '2010-05-01', 200000.0, 'Desks Inc', 'Competitive - Selective tendering'),
        ('I/001', '000', DATE '2011-05-01', 200000.0, 'Desks Inc', 'Non-competitive'),
        ('J/001', '000', DATE '2012-06-01', 200000.0, 'Desks Inc', 'Non-competitive'),  -- a year not over
        ('K/001', '000', DATE '2009-02-01', 200000.0, 'Desks Inc', 'Non-competitive')  -- a year that starts before the list
    ) AS t(contract_number, amendment_number, contract_award_date, total_contract_value, supplier_legal_name, procurement_method)"""


def test_central_contracts_count_once_and_stand_alone(page):
    contracts = page("contracts", CENTRAL, LOADED)
    by_count, by_value = contracts["central_share_by_count"], contracts["central_share"]
    # Of the four of 2009-10 that state a method, one had no competition.
    assert by_count["nominal"][0]["points"] == [["2009-04-01", 0.25], ["2010-04-01", 0], ["2011-04-01", 1]]
    assert by_value["nominal"][0]["points"][0] == ["2009-04-01", 0.1]
    methods = {line["key"]: line["points"][0][1] for line in contracts["central_count_by_method"]["series"]}
    assert methods == {"competitive": 2, "advance_notice": 1, "non_competitive": 1, "unknown": 1}
    # Nothing of it reaches the figures from the departments' disclosure.
    assert contracts["contracts_by_year"] is None
    (source,) = by_count["sources"]
    assert source["basis"]["label"].startswith(
        "contracts above $10,000 awarded by the central buying department"
    )
    assert "20.0% by number (2009-10) and 33.3% by value (2009-10)" in source["caveat"]
    assert "So are 1 that give no award date" in source["caveat"]


def test_central_contracts_say_how_many_the_disclosure_repeats(page):
    disclosed = """
        CREATE TABLE raw.federal_contracts AS SELECT * FROM (VALUES
            ('A00001', DATE '2009-06-01', 300000.0, 300000.0, 'Other name'),  -- B: day and value
            ('A00002', DATE '2009-08-20', 310000.0, 310000.0, 'DESKS INC.')  -- C and D: vendor, near day and value
        ) AS t(procurement_id, contract_date, contract_value, original_value, vendor_name)"""
    about = page("about", CONTRACTS, CENTRAL, LOADED, disclosed)
    (source,) = [row for row in about["sources"] if row["source"] == "canadabuys.contract_history"]
    # of 9 dated ones above $10,000: 2 under the strict rules, 3 under the loose ones
    assert "finds between 22% and 33% of them there" in source["caveat"]
    federal = next(group for group in about["counting"] if group["level"] == "federal")
    (central,) = [row for row in federal["other_measures"] if "central buying" in row["basis"]["label"]]
    assert (central["period_label"], central["amount"]) == ("2011-12", 200_000)


# --- Flags ------------------------------------------------------------------------


def test_year_end_panels_end_with_the_fiscal_year(page):
    flags = page("flags", CONTRACTS)
    panel = flags["year_end"]["panels"][0]
    assert (panel["label"], panel["measure"]) == ("federal contracts", "count")
    assert [panel["months"][0]["month_name"], panel["months"][-1]["month_name"]] == ["April", "March"]
    assert sum(month["share"] for month in panel["months"]) == pytest.approx(1, abs=0.001)
    assert flags["year_end"]["even_share"] == pytest.approx(1 / 12, abs=0.001)


def test_signals_keep_a_fixed_order_and_state_their_threshold(page):
    organizations = "INSERT INTO core.organization_names (level, published_name, name_key, relation) VALUES ('federal', 'Dept', 'dept', 'unmatched')"
    spending = """
        INSERT INTO core.spending
            (level, source, fiscal_year, period_start, period_end, grain, organization, program, measure, amount)
        SELECT 'federal', 'federal.infobase_program', '2024-25', DATE '2024-04-01', DATE '2025-03-31', 'year', 'Dept', program, measure, amount
        FROM (VALUES ('A', 'planned', 100e6), ('A', 'actual', 200e6), ('B', 'planned', 100e6), ('B', 'actual', 10e6),
            ('C', 'planned', 100e6), ('C', 'actual', 20e6)) AS t(program, measure, amount)"""
    flags = page("flags", accountability.TABLES, organizations, CONTRACTS, spending)
    order = [signal.id for signal in SIGNALS]
    found = [signal["id"] for signal in flags["signals"]]
    assert found == [name for name in order if name in found]  # never sorted by count
    for signal in flags["signals"]:
        raised = [
            row
            for row in flags["initiatives"]
            if signal["id"] in {block["signal"] for block in row["signals"]}
        ]
        assert signal["initiatives"] == len(raised) > 0
        assert signal["ordinary_reason"]
    rules = {signal.id: signal.rule for signal in SIGNALS}
    assert f"{SIGNAL_RULES['sole_source']:.0%}" in rules["no_competition"]
    assert not any("waste" in rule for rule in rules.values())
    # Its name matches no organization in the spending data: kept, but without a link to one.
    assert {(row["organization"], row["organization_id"]) for row in flags["initiatives"]} == {("Dept", None)}


# --- Politicians --------------------------------------------------------------------

VOTES = """
    INSERT INTO core.votes (level, source, vote_id, body, session, vote_date, subject)
    SELECT 'federal', 'x', '45-1/' || i, 'House of Commons', '45-1', DATE '2026-01-01' + i::INTEGER, 'Vote ' || i
    FROM range(1, 5) t(i)
"""


def ballots(vote, party, yes, no):
    rows = [("yes", i) for i in range(yes)] + [("no", yes + i) for i in range(no)]
    values = ", ".join(
        f"('federal', 'x', '45-1/{vote}', '{party} {i}', '{party}', '{side}')" for side, i in rows
    )
    return (
        f"INSERT INTO core.vote_ballots (level, source, vote_id, person_name, party, ballot) VALUES {values}"
    )


def test_party_grid_is_symmetric_and_skips_ties_and_independents(page):
    politicians = page(
        "politicians",
        VOTES,
        *(ballots(vote, "Red", 5, 0) for vote in (1, 2, 3, 4)),
        ballots(1, "Blue", 4, 0),
        ballots(2, "Blue", 1, 3),
        ballots(3, "Blue", 2, 2),  # no majority: not compared
        ballots(4, "Blue", 0, 4),
        ballots(1, "Independent", 3, 0),
    )
    (grid,) = politicians["party_agreement"]
    assert grid["period_label"] == "45th Parliament"
    assert [party["key"] for party in grid["parties"]] == ["Red", "Blue"]  # most ballots first
    shares = {(pair["a"], pair["b"]): (pair["share"], pair["votes"]) for pair in grid["pairs"]}
    assert shares[("Red", "Blue")] == (0.3333, 3)
    assert all(shares[(b, a)] == found for (a, b), found in shares.items())
    assert not any("Independent" in pair for pair in shares)

    (dissent,) = politicians["dissent"]["rows"]
    assert (dissent["subject"], dissent["dissenters"], dissent["by_party"]) == ("Vote 2", 1, "Blue 1")


def test_council_division_adds_up(page):
    council = "INSERT INTO core.votes (level, source, vote_id, body, session, subject) VALUES "
    council += ", ".join(
        f"('toronto', 'x', 'v{i}', 'City Council', '2022-2026', 'Item {i}')" for i in range(3)
    )
    sides = {"v0": (20, 0), "v1": (18, 2), "v2": (10, 10)}
    cast = ", ".join(
        f"('toronto', 'x', '{vote}', 'Member {i}', '{'yes' if i < yes else 'no'}')"
        for vote, (yes, no) in sides.items()
        for i in range(yes + no)
    )
    chart = page(
        "politicians",
        council,
        f"INSERT INTO core.vote_ballots (level, source, vote_id, person_name, ballot) VALUES {cast}",
    )["council_division"]
    (row,) = chart["rows"]
    assert (row["term"], row["votes"]) == ("2022–2026", 3)
    assert (row["unanimous"], row["lopsided"], row["divided"]) == (0.3333, 0.3333, 0.3333)


def test_people_are_listed_by_name_and_summarized_without_a_ranking(page):
    # Twelve members, four quarters each; member 1 spends most.
    people = """
        INSERT INTO core.expenses (level, source, person_name, role, party, category, period_start, period_end, amount)
        SELECT 'federal', 'parliament.commons_expenses', 'Last' || chr(76 - m::INTEGER) || ', First', 'mp', 'Red', c,
            DATE '2025-04-01' + to_months((3 * q)::INTEGER), DATE '2025-06-30' + to_months((3 * q)::INTEGER),
            CASE c WHEN 'travel' THEN 1000 * (m + 1) ELSE 50000 END
        FROM range(0, 12) a(m), range(0, 4) b(q), (VALUES ('staff_salaries'), ('travel')) d(c)
    """
    politicians = page("politicians", people)
    names = [row["name"] for row in politicians["people"]["rows"]]
    assert names == sorted(names)
    (spread,) = politicians["expense_spread"]
    travel = next(measure for measure in spread["measures"] if measure["key"] == "travel")
    assert travel["members"] == 12
    assert travel["low"] < travel["median"] < travel["high"]
    assert travel["median"] == 26000
    assert not any(name in json.dumps(spread) for name in names)


# --- Sunshine List --------------------------------------------------------------------


def test_histogram_counts_everyone_once(page):
    prices = ", ".join(
        f"('cpi', '{place}', DATE '{year}-{month:02d}-01', {value}, 'x')"
        for place in ("Ontario", "Canada")
        for year, value in ((1996, 100), (2025, 200))
        for month in range(1, 13)
    )
    ontario = page(
        "ontario_finances",
        f"INSERT INTO core.reference_series (series, geography, period_date, value, source) VALUES {prices}",
        "INSERT INTO core.public_salaries (level, source, year, sector, employer, job_title, salary) "
        "SELECT 'ontario', 'ontario.public_salaries', y, 'Universities', 'A university', 'Professor', 100000 + 997 * i "
        "FROM range(0, 250) t(i), (VALUES (1996), (2025)) s(y)",
    )
    chart = ontario["public_salaries"]["pay_distribution"]
    assert [year["year"] for year in chart["years"]] == [1996, 2025]
    for year in chart["years"]:
        assert sum(year["bins"]) == year["headcount"] == 250
        assert chart["bin_start"] + chart["bin_width"] * (len(year["bins"]) - 1) == chart["top_code"]
    first, last = chart["years"]
    assert (first["indexed_threshold"], first["indexed"]) == (100000, 250)
    assert last["indexed_threshold"] == 200000
    assert last["indexed"] == sum(1 for i in range(250) if 100000 + 997 * i >= 200000)
    assert f"{last['indexed']:,} were above $200,000" in chart["headline"]


# --- Results ---------------------------------------------------------------------------


def test_targets_by_year_and_department(page):
    federal = page(
        "federal",
        "CREATE TABLE raw.infobase_results (fy_ef VARCHAR, doc VARCHAR, organization VARCHAR, target_status VARCHAR)",
        """INSERT INTO raw.infobase_results
           SELECT '2024-25', 'Departmental Results Report', CASE WHEN i < 20 THEN 'Large' ELSE 'Small' END,
               CASE WHEN i % 4 = 0 THEN 'not met' WHEN i % 4 = 1 THEN 'to be achieved' WHEN i = 2 THEN NULL ELSE 'met' END
           FROM range(0, 24) t(i)""",
    )
    (year,) = federal["results_by_year"]["rows"]
    assert (year["met"], year["not_met"], year["to_be_achieved"], year["not_available"]) == (11, 6, 6, 1)
    chart = federal["results_by_department"]
    assert [row["organization"] for row in chart["rows"]] == ["Large"]  # Small has 3 with a result
    assert chart["left_out"] == 1
    assert chart["rows"][0]["share_met"] == round(9 / 14, 4)


# --- Overview ----------------------------------------------------------------------------


def test_per_hundred_panels_and_deficit(page):
    months = ", ".join(
        f"('federal', 'federal.fiscal_monitor', 'month', DATE '2024-04-01' + to_months({i}), "
        f"last_day(DATE '2024-04-01' + to_months({i})), '{measure}', {amount})"
        for i in range(15)
        for measure, amount in (("actual", 50e9), ("revenue", 45e9))
    )
    columns = "(level, source, grain, period_start, period_end, measure, amount)"
    overview = page(
        "overview",
        f"INSERT INTO core.spending {columns} VALUES {months}",
        "CREATE OR REPLACE TABLE core.sectors AS SELECT * FROM (VALUES ('Health', 1), ('Education', 2)) t(sector, sort_order)",
        "INSERT INTO core.spending (level, source, grain, period_start, period_end, measure, sector, amount) VALUES "
        "('ontario', 'reference.cofog_component', 'year', '2024-04-01', '2025-03-31', 'actual', 'Health', 60e9), "
        "('ontario', 'reference.cofog_component', 'year', '2024-04-01', '2025-03-31', 'actual', 'Education', 40e9)",
    )
    full, partial = overview["federal_balance"]["rows"]
    assert (full["balance"], full["partial_label"]) == (-60e9, None)
    assert partial["partial_label"] == "April to June only"
    assert "$60 billion more than its revenue in 2024-25" in overview["federal_balance"]["headline"]
    (panel,) = overview["per_hundred"]["panels"]
    assert (panel["level"], panel["period_label"], panel["total"]) == ("ontario", "2024-25", 100e9)
    assert [(row["label"], row["value"]) for row in panel["rows"]] == [("Health", 0.6), ("Education", 0.4)]
    assert overview["answer"] == "Of every $100 Ontario spends, $60 goes to health"


# --- Headlines and breaks --------------------------------------------------------------------


def test_headlines_fall_back_when_there_is_nothing_to_say():
    """Every rule answers None for a missing block, so the site shows the topic title."""
    assert say.per_person_trend(None, "x", "X") is None
    assert say.per_person_trend(yearly([1, 2]), "x", "X") is None  # too short for a trend
    assert say.year_on_year(None, "x", "{value} in {period}") is None
    for rule in (say.balance, say.hundred, say.flow, say.size_bands, say.bids, say.year_end, say.party_grid):
        assert rule(None) is None
    for rule in (
        say.pay_distribution,
        say.council,
        say.targets_by_year,
        say.targets_by_department,
        say.wards,
    ):
        assert rule(None) is None
    assert titled(None, "anything") is None
    assert ranked([], "cad", "2025", []) is None


def test_change_is_never_worked_out_across_a_break():
    cut = {"date": "2015-01-01", "label": "Wider count", "kind": "break"}
    values = [100, 100, 100, 100, 100, 300, 300, 330]
    assert "rose 230%" in say.per_person_trend(yearly(values), "x", "Spending")
    text = say.per_person_trend(yearly(values, events=[cut]), "x", "Spending")
    assert "rose 10% after inflation between 2015 and 2017" in text
    # Too few years after the break: describe the stretch before it instead.
    text = say.per_person_trend(yearly(values[:7], events=[cut]), "x", "Spending")
    assert "between 2010 and 2014" in text
    first_after = yearly(values[:6], events=[cut])
    assert say.year_on_year(first_after, "x", "{value} in {period}") == "$300 in 2015"


def test_incomplete_and_unfinished_periods_stay_out_of_headlines():
    block = yearly([1, 100, 110, 120, 5], incomplete_before=date(2011, 1, 1), partial_after=date(2014, 1, 1))
    text = say.per_person_trend(block, "x", "Spending")
    assert "rose 20% after inflation between 2011 and 2013" in text


def test_a_cut_can_apply_to_one_line_only():
    cut = {"date": "2012-01-01", "label": "Cut", "kind": "break", "series_key": "y"}
    block = yearly([1, 2, 3, 4], events=[cut])
    points = say.points_of(block, "x")
    assert len(say.segments(block, "x", points)) == 1
    assert len(say.segments(block, "y", points)) == 2


def test_known_breaks_are_configured():
    assert {source: [found.day.year for found in cuts] for source, cuts in BREAKS.items()} == {
        "public_accounts.transfer_payments": [2009],
        "public_accounts.professional_services": [2009],
        "ontario.fao_spending": [2024],
        "toronto.operating_budget": [2022],
        "legislatures.fir_toronto": [2013, 2023],
        "legislatures.politician_pay_history": [2001],
        "government_finances.reference_tables": [1983, 1993, 2001, 2005, 2016],
        "federal_finances.debt_charges": [2017],
        "ontario_finances.annual_report": [2021],
        "donations.elections_canada": [2004, 2007, 2015],
    }
    assert INCOMPLETE_BEFORE["federal.grants"].year == 2018
    assert breaks("no such source") == []
    assert breaks("toronto.operating_budget", "toronto")[0]["series_key"] == "toronto"


def test_a_change_of_law_cites_the_page_that_says_so():
    cuts = breaks("donations.elections_canada")
    assert all(cut["source"]["url"].startswith("https://") and cut["source"]["name"] for cut in cuts)
    assert "source" not in breaks("toronto.operating_budget")[0]  # the figures' own source says it
    assert (
        citation({"source": {"name": "An Act", "url": "https://example.org/act"}})
        == " See [An Act](https://example.org/act)."
    )
    assert citation({"text": "Nothing to cite"}) == ""


@pytest.mark.parametrize(
    ("amount", "words"),
    [
        (187814, "$187,814"),
        (999.6e6, "$1 billion"),
        (55.25e9, "$55.2 billion"),
        (-3e6, "−$3 million"),
        (536e9, "$536 billion"),
    ],
)
def test_money_in_words(amount, words):
    assert say.money(amount) == words


def test_small_shares_do_not_read_as_nothing():
    assert say.pct(0.003) == "0.3%"
    assert say.change(100.5, 100) == "stayed about the same"


# --- Income and forecasts ---------------------------------------------------------------

CITY_INCOME = """
    INSERT INTO core.spending
        (level, source, fiscal_year, period_start, period_end, grain, organization, program, measure, amount)
    SELECT 'toronto', 'legislatures.fir_toronto', '2024', DATE '2024-01-01', DATE '2024-12-31', 'year', line, kind, 'revenue', amount
    FROM (VALUES ('Taxation', 'Property taxation', 600e6), ('Ontario grants', 'Conditional grants', 300e6),
        ('Investment income', 'Other revenue', 95e6), ('Donations', 'Other revenue', 4e6), ('Other - Others', 'Other revenue', 1e6)
    ) AS t(line, kind, amount)"""


def test_city_income_names_property_tax_and_adds_up(page):
    block = page("toronto_finances", CITY_INCOME)["city_revenue"]
    assert [(row["label"], row["value"]) for row in block["rows"]] == [
        ("Property taxation", 600_000_000),
        ("Grants from Ontario and Ottawa", 300_000_000),
        ("Investment income", 95_000_000),
        ("Other revenue", 5_000_000),
    ]
    assert block["wholes"][0]["amount"] == 1_000_000_000
    assert block["headline"] == "Property taxation made up 60% of the City's revenue in 2024"
    assert block["sources"][0]["basis"]["label"] == "all revenue in the City's yearly accounts"


def test_development_charges_by_year_are_not_city_spending(page):
    toronto = page(
        "toronto_finances",
        """INSERT INTO core.spending (level, source, fiscal_year, period_start, period_end, grain, category, measure, amount)
           SELECT 'toronto', 'toronto.development_charges', year(day)::VARCHAR, day::DATE, last_day(day::DATE), 'month',
               'Development charges', 'revenue', CASE year(day) WHEN 2021 THEN 10e6 ELSE 5e6 END
           FROM range(DATE '2021-01-01', DATE '2023-01-01', INTERVAL 1 MONTH) AS t(day)""",
    )
    block = toronto["development_charges"]
    assert block["nominal"][0]["points"] == [["2021-01-01", 120_000_000], ["2022-01-01", 60_000_000]]
    assert block["headline"] == (
        "Developers paid the City $60 million in development charges in 2022, down 50% from 2021"
    )
    assert block["sources"][0]["covers"] == "2021 to 2022"
    assert toronto["stats"] == []
    spending = page("toronto")
    assert spending["annual_spending"] is None
    assert spending["stats"] == []


FORECAST = """
    CREATE TABLE raw.ontario_quarterly_finances AS SELECT * FROM (VALUES
        ('2025-26', 3, 'Health', 90.0, 95.0), ('2026-27', 1, 'Health', 100.0, 130.0), ('2026-27', 1, 'Interest on Debt', 20.0, 20.0)
    ) AS t(fiscal_year, quarter, organization, plan, outlook)"""


def test_forecast_covers_the_year_under_way(page):
    block = page("ontario", FORECAST)["outlook"]
    assert [(row["label"], row["value"], row["note"]) for row in block["rows"]] == [
        ("Health", 130_000_000, "$30 million above plan"),
        ("Interest on Debt", 20_000_000, None),
    ]
    assert block["headline"] == "Ontario expects to spend $150 million in 2026-27, $30 million above plan"
    assert block["sources"][0]["as_of"] == "2026-06-30"


def test_forecast_goes_once_the_year_is_known(page):
    spent = """
        INSERT INTO core.spending
            (level, source, fiscal_year, period_start, period_end, grain, organization, measure, amount)
        VALUES ('ontario', 'ontario.fao_spending', '2026-27', DATE '2027-01-01', DATE '2027-03-31', 'quarter', 'Health',
            'actual', 1e6)"""
    assert page("ontario", FORECAST, spent)["outlook"] is None
