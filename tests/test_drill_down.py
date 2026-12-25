"""The explorer, signals, votes and ridings, exported from small made-up data."""

from datetime import date

import pytest

from export.common import dollars, real_change
from export.pages.explore import plan_block
from export.sources import DERIVED, SOURCES
from ingest import accountability
from ingest.common import connect

PAGES = "explore,flags,votes,ridings,governments"


@pytest.fixture
def export_pages(run_export):
    return lambda: run_export("--only", PAGES)


def test_empty_database_gives_empty_files(tmp_path, export_pages):
    connect(tmp_path / "test.duckdb").close()
    _, pages = export_pages()
    assert pages["explore/federal/index"]["years"] is None
    assert pages["flags"]["initiatives"] is None
    assert pages["ridings"]["ridings"] is None
    assert pages["votes"]["levels"] is None
    assert pages["explore"]["levels"] is None
    # Nothing is loaded, but the reader is still told what will never be there.
    assert pages["explore/ontario/index"]["missing"]


SPENDING = """
    INSERT INTO core.spending
        (level, source, fiscal_year, period_start, period_end, grain, organization, program, category, sector, measure, amount)
    SELECT 'federal', source, y || '-' || right((y + 1)::VARCHAR, 2), make_date(y, 4, 1), make_date(y + 1, 3, 31), 'year',
        organization, program, category, sector, measure, amount
    FROM (VALUES
        ('federal.infobase_org', 2023, 'Department of Ports', NULL, NULL, 'Economy and jobs', 'actual', 900e6),
        ('federal.infobase_org', 2023, 'Department of Ports', NULL, NULL, 'Economy and jobs', 'authority', 950e6),
        ('federal.infobase_org', 2024, 'Department of Ports', NULL, NULL, 'Economy and jobs', 'actual', 1000e6),
        ('federal.infobase_org', 2024, 'Department of Ports', NULL, NULL, 'Economy and jobs', 'authority', 1600e6),
        ('federal.infobase_org', 2024, 'Secret Service', NULL, NULL, 'Public safety and justice', 'actual', 50e6),
        ('federal.infobase_program', 2023, 'Department of Ports', 'Dredging', NULL, 'Environment', 'actual', 300e6),
        ('federal.infobase_program', 2024, 'Department of Ports', 'Dredging', NULL, 'Environment', 'actual', 390e6),
        ('federal.infobase_program', 2024, 'Department of Ports', 'Dredging', NULL, 'Environment', 'planned', 300e6),
        ('federal.infobase_program', 2024, 'Department of Ports', 'Docks', NULL, 'Economy and jobs', 'actual', 600e6),
        ('federal.infobase_program', 2024, 'Department of Ports', 'Docks', NULL, 'Economy and jobs', 'planned', 590e6),
        ('federal.infobase_object', 2024, 'Department of Ports', NULL, 'Personnel', NULL, 'actual', 1100e6),
        ('federal.infobase_object', 2024, 'Department of Ports', NULL, 'External revenues', NULL, 'actual', -100e6)
    ) AS t(source, y, organization, program, category, sector, measure, amount)
"""


@pytest.fixture
def small_government(tmp_path):
    """Two federal organizations, two years, a minister, contracts and prices that double."""
    con = connect(tmp_path / "test.duckdb")
    con.execute(accountability.TABLES)
    con.execute(SPENDING)
    con.execute("""
        INSERT INTO core.organizations VALUES
            ('federal', '1', 'Department of Ports', 'Ministerial Departments'), ('federal', '2', 'Secret Service', NULL)""")
    con.execute("""
        INSERT INTO core.organization_names (level, published_name, name_key, organization_id, relation) VALUES
            ('federal', 'Department of Ports', 'department of ports', '1', 'same'),
            ('federal', 'Ports Canada', 'ports canada', '1', 'renamed'),
            ('federal', 'Secret Service', 'secret service', '2', 'same')""")
    con.execute("""
        INSERT INTO core.program_objects VALUES
            ('federal', '2024-25', DATE '2024-04-01', 'Department of Ports', 'Dredging', 'Personnel', 390e6),
            ('federal', '2024-25', DATE '2024-04-01', 'Department of Ports', 'Docks', 'Personnel', 700e6),
            ('federal', '2024-25', DATE '2024-04-01', 'Department of Ports', 'Docks', 'External revenues', -100e6)""")
    con.execute("""
        INSERT INTO core.organization_ministers VALUES
            ('federal', '1', 'Ann Early', 'Blue', 'Minister of Ports', 'department', DATE '2020-01-01', DATE '2024-03-31'),
            ('federal', '1', 'Bob Late', 'Red', 'Minister of Ports', 'department', DATE '2024-04-01', NULL)""")
    con.execute("""
        INSERT INTO core.governments VALUES
            ('federal', DATE '2020-01-01', DATE '2024-06-30', 'Pat First', 'Prime Minister', 'Blue', '1', false, NULL, NULL),
            ('federal', DATE '2024-07-01', NULL, 'Sam Second', 'Prime Minister', 'Red', '2', true, NULL, NULL)""")
    con.execute("""
        INSERT INTO core.contracts (level, source, contract_id, organization, vendor, contract_date, value, original_value) VALUES
            ('federal', 'federal.contracts', 'c1', 'Ports Canada', 'Big Dig Inc.', DATE '2024-05-01', 9e6, 9e6)""")
    # Prices double from one fiscal year to the next.
    con.execute("""
        INSERT INTO core.reference_series
        SELECT 'cpi', 'Canada', day::DATE, CASE WHEN day < DATE '2024-04-01' THEN 100 ELSE 200 END, 'x', 'x'
        FROM range(DATE '2023-01-01', DATE '2025-04-01', INTERVAL 1 MONTH) AS t(day)""")
    con.close()


def test_children_add_up_to_their_parent(small_government, export_pages):
    _, pages = export_pages()
    year = pages["explore/federal/years/2024-25"]
    assert year["amount"] == 1_050_000_000 == sum(node["amount"] for node in year["sectors"])
    for sector in year["sectors"]:
        parts = [node["amount"] for node in year["organizations"] if node["sector"] == sector["id"]]
        assert sum(parts) == sector["amount"]
    # $10 million of the department is in no program. It stays in the department's own sector.
    assert {node["id"]: node["amount"] for node in year["sectors"]} == {
        "economy_and_jobs": 610_000_000,
        "environment": 390_000_000,
        "public_safety_and_justice": 50_000_000,
    }

    ports = pages["explore/federal/organizations/1"]["years"][-1]
    assert [(node["id"], node["amount"]) for node in ports["programs"]] == [
        ("docks", 600_000_000),
        ("dredging", 390_000_000),
        ("not-broken-down", 10_000_000),
    ]
    assert sum(node["amount"] for node in ports["categories"]) == ports["amount"] == 1_000_000_000
    by_program = {}
    for program, _, amount, _, _ in ports["program_categories"]:
        by_program[program] = by_program.get(program, 0) + amount
    assert by_program == {0: 600_000_000, 1: 390_000_000}


def test_change_takes_out_inflation_and_plans_sit_beside_actuals(small_government, export_pages):
    _, pages = export_pages()
    before, now = pages["explore/federal/organizations/1"]["years"]
    assert (before["change_status"], before["change_real"]) == ("first_year", None)
    # 900 to 1,000 while prices doubled is a fall of 44%.
    assert (now["change_status"], now["change_real"]) == ("ok", -0.4444)
    assert now["plan"] == {
        "measure": "authority",
        "plan": 1_600_000_000,
        "actual": 1_000_000_000,
        "gap": -600_000_000,
        "gap_share": -0.375,
    }
    docks, dredging, _ = now["programs"]
    assert docks["change_status"] == "new"
    assert dredging["plan"]["gap_share"] == 0.3


def test_each_year_names_its_own_minister_and_government(small_government, export_pages):
    _, pages = export_pages()
    before, now = pages["explore/federal/organizations/1"]["years"]
    assert [row["name"] for row in before["ministers"]] == ["Ann Early"]
    assert [row["name"] for row in now["ministers"]] == ["Bob Late"]
    governments = pages["explore/federal/years/2024-25"]["governments"]
    assert [(row["leader"], row["days_in_year"]) for row in governments] == [
        ("Pat First", 91),
        ("Sam Second", 274),
    ]


def test_records_of_a_renamed_organization_are_found(small_government, export_pages):
    _, pages = export_pages()
    records = pages["explore/federal/organizations/1"]["years"][-1]["records"]
    assert [(kind["kind"], kind["total_count"], kind["rows"][0]["name"]) for kind in records] == [
        ("contracts", 1, "Big Dig Inc.")
    ]


def test_signals_use_the_shared_thresholds(small_government, export_pages):
    _, pages = export_pages()
    found = {
        (row["id"], block["signal"]): block
        for row in pages["flags"]["initiatives"]
        for block in row["signals"]
    }
    # Dredging spent 30% over its plan and the department left 37.5% unspent. Docks was 2% over.
    assert set(found) == {("federal/1/dredging", "over_plan"), ("federal/1", "unspent")}
    over = found["federal/1/dredging", "over_plan"]
    assert (over["metric"], over["amount"]) == (0.3, 90_000_000)
    assert [year["fiscal_year"] for year in over["years"]] == ["2024-25"]


def test_contract_growth_is_dated_when_it_happened(tmp_path, small_government, export_pages):
    con = connect(tmp_path / "test.duckdb")
    con.execute("""
        INSERT INTO core.contracts (level, source, contract_id, organization, vendor, contract_date, value, original_value) VALUES
            ('federal', 'federal.contracts', 'c2', 'Ports Canada', 'Crane Ltd.', DATE '2021-05-01', 50e6, 10e6)""")
    con.execute("""
        CREATE TABLE raw.federal_contracts AS SELECT * FROM (VALUES
            ('c2', 20211, 'C', 'r1', 10e6::DOUBLE, false), ('c2', 20223, 'A', 'r2', 15e6::DOUBLE, false),
            ('c2', 20241, 'A', 'r3', 50e6::DOUBLE, true)
        ) AS t(contract_id, quarter_key, instrument_type, reference_number, contract_value, is_latest)""")
    con.execute("ALTER TABLE raw.federal_contracts ADD COLUMN economic_object_code VARCHAR")
    con.close()
    _, pages = export_pages()
    signals = {row["id"]: row for row in pages["flags"]["initiatives"]}
    growth = next(block for block in signals["federal/1"]["signals"] if block["signal"] == "contract_growth")
    assert (growth["metric"], growth["amount"]) == (4.0, 40_000_000)
    assert [(year["fiscal_year"], year["amount"]) for year in growth["years"]] == [
        ("2022-23", 5_000_000),
        ("2024-25", 35_000_000),
    ]
    assert growth["cases"][0]["award_year"] == "2021-22"


def test_grants_go_to_the_member_of_the_day(tmp_path, export_pages):
    con = connect(tmp_path / "test.duckdb")
    con.execute(accountability.TABLES)
    con.execute("""
        INSERT INTO core.member_terms VALUES
            ('federal', '1', 'Ann Early', 'Blue', 'Port—Harbour', 'portharbour', 'X', NULL, '2015-10-19', '2020-06-30', 'person'),
            ('federal', '2', 'Bob Late', 'Red', 'Port—Harbour', 'portharbour', 'X', NULL, '2020-09-01', NULL, 'person')""")
    con.execute("""
        INSERT INTO core.riding_names VALUES ('Port--Harbour (2013)', 'portharbour', 'same'), ('Not Coded', NULL, 'unmatched')""")
    con.execute(
        "INSERT INTO core.load_log VALUES ('federal.grants', 'core.grants', 1, TIMESTAMP '2021-06-01')"
    )
    con.execute("""
        INSERT INTO core.grants (level, source, grant_id, district, recipient, agreement_date, value) VALUES
            ('federal', 'federal.grants', 'g1', 'Port--Harbour (2013)', 'A', '2020-06-30', 100),
            ('federal', 'federal.grants', 'g2', 'Port--Harbour (2013)', 'B', '2020-09-01', 200),
            ('federal', 'federal.grants', 'g3', 'Port--Harbour (2013)', 'C', '2020-07-15', 400),
            ('federal', 'federal.grants', 'g4', 'Not Coded', 'D', '2020-09-01', 800),
            ('federal', 'federal.grants', 'g5', NULL, 'E', '2020-09-01', 1600),
            ('federal', 'federal.grants', 'g6', 'Port--Harbour (2013)', 'F', '2021-09-01', 3200)""")
    con.close()
    _, pages = export_pages()
    page = pages["ridings"]
    (riding,) = page["ridings"]
    held = [(riding["members"][row["member"]]["name"], row["value"]) for row in riding["years"]]
    assert held == [("Ann Early", 100), ("Bob Late", 200)]
    # The seat was empty on g3's day, g4 names no riding, g5 states none. g6 is dated after the
    # file was published, so the year it claims is left out.
    (year,) = page["years"]
    assert (year["fiscal_year"], year["complete"]) == ("2020-21", False)
    assert (year["grants"], year["linked"], year["no_riding_stated"]) == (5, 2, 1)
    assert year["linked_share"] == 0.4
    assert page["coverage"]["rows"][0]["not_matched"] == 2
    assert page["answer"] is None  # says nothing about a year that is not finished


def test_member_ballots_line_up_with_votes(tmp_path, export_pages):
    con = connect(tmp_path / "test.duckdb")
    con.execute("""
        INSERT INTO core.bills (level, source, bill_id, session, number, title, bill_type, introduced_date) VALUES
            ('ontario', 'x', '43-1/174', '43-1', '174', 'Supply Act, 2024', 'Government Bill', '2024-03-18')""")
    con.execute("""
        INSERT INTO core.votes (level, source, vote_id, session, vote_date, subject, bill_number, result, yeas, nays) VALUES
            ('ontario', 'x', '43-1/1', '43-1', '2024-03-19', 'Second Reading of Bill 174', '174', 'Carried', 1, 1),
            ('ontario', 'x', '43-1/2', '43-1', '2024-03-20', 'Motion for closure on Third Reading of Bill 174', '174', 'Carried', 1, 0),
            ('federal', 'x', '44-1/9', '44-1', '2022-03-24', 'Concurrence in estimates', NULL, 'Agreed To', 1, 0)""")
    con.execute("""
        INSERT INTO core.vote_ballots (level, source, vote_id, person_name, party, district, ballot) VALUES
            ('ontario', 'x', '43-1/1', 'Zoé', 'Blue', 'A', 'yes'), ('ontario', 'x', '43-1/1', 'Bob', 'Red', 'B', 'no'),
            ('ontario', 'x', '43-1/2', 'Zoe', 'Blue', 'A', 'yes'),
            ('ontario', 'x', '43-1/2', 'Acting Speaker', NULL, NULL, 'yes')""")
    accountability.load_money_votes(con)
    con.close()
    _, pages = export_pages()
    page = pages["votes/ontario"]
    (item,) = page["items"]
    assert (item["kind"], item["fiscal_year"], item["votes"]) == ("appropriation", "2023-24", [0, 1])
    assert [vote["decides"] for vote in page["votes"]] == [True, False]
    assert {row["name"]: row["ballots"] for row in page["members"]} == {"Zoé": "yy", "Bob": "n."}
    assert [row["party"] for row in page["votes"][1]["parties"]] == ["Blue", "Not identified"]
    # A motion that does not say which year it funds is left without one.
    (motion,) = pages["votes/federal"]["items"]
    assert (motion["kind"], motion["fiscal_year"], motion["fiscal_year_basis"]) == ("estimates", None, None)
    # Only the vote that decides the bill counts for a party. The other is on procedure.
    (government,) = [row for row in pages["votes"]["levels"] if row["level"] == "ontario"]
    (period,) = government["periods"]
    assert (period["votes"], period["deciding"], period["deciding_with_ballots"]) == (2, 1, 1)
    assert period["by_party"]["rows"] == [
        {"party": "Blue", "yes": 1, "no": 0, "other": 0},
        {"party": "Red", "yes": 0, "no": 1, "other": 0},
    ]
    assert page["votes"][0]["parties"][0] == {
        "party": "Blue",
        "yes": 1,
        "no": 0,
        "paired": 0,
        "absent": 0,
        "other": 0,
    }


def test_second_export_changes_nothing_and_stale_files_go(tmp_path, small_government, export_pages):
    _, first = export_pages()
    stale = tmp_path / "out" / "data" / "explore" / "federal" / "organizations" / "gone.json"
    stale.write_text("{}", encoding="utf-8")
    _, second = export_pages()
    assert not stale.exists()
    assert second == first
    lines, _ = export_pages()
    assert all(line.startswith("unchanged") for line in lines)


def test_fiscal_year_dates():
    assert accountability.fiscal_year_of(date(2024, 3, 31)) == "2023-24"
    assert accountability.fiscal_year_of(date(2024, 4, 1)) == "2024-25"
    assert accountability.fiscal_year_of(date(1999, 4, 1)) == "1999-00"


# --- Signals and the explorer share one list -----------------------------------------


def test_explorer_shows_the_signals_of_its_own_programs(small_government, export_pages):
    _, pages = export_pages()
    shown = pages["explore/federal/organizations/1"]["signals"]
    assert {(row["id"], row["program_id"], row["signal"]) for row in shown} == {
        ("federal/1/dredging", "dredging", "over_plan"),
        ("federal/1", None, "unspent"),
    }
    assert {row["id"] for row in shown} == {row["id"] for row in pages["flags"]["initiatives"]}


def test_pandemic_years_are_marked_and_kept(tmp_path, small_government, export_pages):
    con = connect(tmp_path / "test.duckdb")
    con.execute("""
        INSERT INTO core.spending
            (level, source, fiscal_year, period_start, period_end, grain, organization, program, sector, measure, amount)
        SELECT 'federal', 'federal.infobase_program', '2020-21', DATE '2020-04-01', DATE '2021-03-31', 'year',
            'Department of Ports', 'Relief', 'Economy and jobs', measure, amount
        FROM (VALUES ('planned', 100e6), ('actual', 400e6)) AS t(measure, amount)""")
    con.close()
    _, pages = export_pages()
    flags = pages["flags"]
    assert flags["marked_years"]["years"] == ["2020", "2020-21", "2021", "2021-22"]
    relief = next(row for row in flags["initiatives"] if row["program"] == "Relief")
    assert [year["fiscal_year"] for year in relief["signals"][0]["years"]] == ["2020-21"]
    over = next(signal for signal in flags["signals"] if signal["id"] == "over_plan")
    assert over["initiatives"] == 2
    assert over["headline"].endswith("1 only in the pandemic years")


def test_money_under_plan_mirrors_money_over_plan(tmp_path, small_government, export_pages):
    con = connect(tmp_path / "test.duckdb")
    con.execute(
        """UPDATE core.spending SET amount = 1000e6 WHERE program = 'Docks' AND measure = 'planned'"""
    )
    con.close()
    _, pages = export_pages()
    (under,) = [
        block
        for row in pages["flags"]["initiatives"]
        for block in row["signals"]
        if block["signal"] == "under_plan"
    ]
    assert (under["metric"], under["amount"]) == (0.4, 400_000_000)


def test_negative_spending_is_not_money_left_unspent(tmp_path, small_government, export_pages):
    # A body that earns more than it costs, such as the Grain Commission in some years.
    con = connect(tmp_path / "test.duckdb")
    con.execute(
        """UPDATE core.spending SET amount = -20e6
           WHERE source = 'federal.infobase_org' AND fiscal_year = '2024-25' AND measure = 'actual'"""
    )
    con.close()
    _, pages = export_pages()
    raised = {block["signal"] for row in pages["flags"]["initiatives"] for block in row["signals"]}
    assert "unspent" not in raised


def test_a_gap_is_no_share_of_a_token_plan():
    def share(plan):
        return plan_block({"plan_measure": "budget", "plan": plan, "actual": 5e9})["gap_share"]

    assert share(1000) is None  # Ontario's placeholder for what it cannot foresee
    assert share(-5e6) is None
    assert share(4e9) == 0.25


def test_every_source_says_which_government_it_is_about():
    assert {info["level"] for info in SOURCES.values()} == {"federal", "ontario", "toronto", None}
    assert SOURCES["accountability.ola_members"]["level"] == "ontario"
    assert not DERIVED & set(SOURCES)


def test_about_leaves_out_runs_that_only_reshape_other_sources(tmp_path, run_export):
    con = connect(tmp_path / "test.duckdb")
    con.execute("""
        INSERT INTO core.load_log (source, core_table, row_count) VALUES
            ('accountability.all', 'core.governments', 1), ('accountability.parlinfo', 'core.governments', 1)""")
    con.close()
    _, pages = run_export("--only", "about")
    assert [(row["source"], row["level"]) for row in pages["about"]["sources"]] == [
        ("accountability.parlinfo", "federal")
    ]


def test_thresholds_in_words():
    assert (dollars(50e6), dollars(1e9)) == ("$50 million", "$1 billion")


def test_no_change_without_a_year_to_compare():
    assert real_change(None, "federal", 5, None, date(2024, 4, 1)) is None
    assert real_change(None, "federal", 5, -1, date(2024, 4, 1)) is None


# --- Staff and payees ----------------------------------------------------------------


@pytest.fixture
def staffed_government(tmp_path, small_government):
    """The same, with staff for three organizations and the payments of one, before and after 2009."""
    con = connect(tmp_path / "test.duckdb")
    con.execute("""
        INSERT INTO core.staffing
        SELECT 'federal', 'federal.infobase_staff', y || '-' || right((y + 1)::VARCHAR, 2), make_date(y, 4, 1),
            make_date(y + 1, 3, 31), organization, program, measure, fte, 'x'
        FROM (VALUES
            (2023, 'Department of Ports', 'Docks', 'actual', 7000), (2024, 'Department of Ports', 'Docks', 'actual', 8000),
            (2024, 'Department of Ports', 'Dredging', 'actual', 3000), (2024, 'Department of Ports', 'Docks', 'planned', 9000),
            (2024, 'Judges', 'Courts', 'actual', 20), (2024, 'Small Office', 'All', 'actual', 100)
        ) AS t(y, organization, program, measure, fte)""")
    con.execute("""
        INSERT INTO core.spending
            (level, source, fiscal_year, period_start, period_end, grain, organization, category, measure, amount)
        SELECT 'federal', source, '2024-25', DATE '2024-04-01', DATE '2025-03-31', 'year', organization, category, 'actual', amount
        FROM (VALUES ('federal.infobase_org', NULL), ('federal.infobase_object', 'Personnel')) AS s(source, category),
            (VALUES ('Judges', 20e6), ('Small Office', 12e6)) AS o(organization, amount)""")
    con.execute("""
        INSERT INTO core.organizations VALUES ('federal', '3', 'Judges', NULL), ('federal', '4', 'Small Office', NULL)""")
    con.execute("""
        INSERT INTO core.organization_names (level, published_name, name_key, organization_id, relation) VALUES
            ('federal', 'Judges', 'judges', '3', 'same'), ('federal', 'Small Office', 'small office', '4', 'same')""")
    con.execute("""
        INSERT INTO core.payments (level, source, fiscal_year, period_start, period_end, organization, program, payee, payment_type,
            amount, source_file)
        SELECT 'federal', 'public_accounts.transfer_payments', y || '-' || lpad(((y + 1) % 100)::VARCHAR, 2, '0'),
            make_date(y, 4, 1), make_date(y + 1, 3, 31), 'Ports Canada', program, payee, 'transfer', amount, 'x'
        FROM (VALUES
            (2007, 'Harbour Grants', 'Port A', 1e6), (2008, 'Harbour grants', 'Port A', 2e6),
            (2024, 'Harbour Grants', 'Port A', 3e6), (2024, 'Harbour grants', 'Port B', 4e6),
            (2024, 'Harbour Grants', 'Accounts under $100,000', 5e6), (2024, 'Fish', 'Port A', 1e6)
        ) AS t(y, program, payee, amount)
        UNION ALL SELECT 'federal', 'public_accounts.transfer_payments', '2024-25', DATE '2024-04-01', DATE '2025-03-31',
            'Ports Canada', 'Boats', 'Boat ' || i, 'transfer', 1000, 'x' FROM range(12) AS t(i)""")
    con.close()


def test_staff_and_what_each_costs(staffed_government, export_pages):
    _, pages = export_pages()
    staff = pages["explore/federal/organizations/1"]["staff"]
    lines = {line["key"]: line["points"] for line in staff["people"]["nominal"]}
    assert lines == {
        "actual": [["2023-04-01", 7000], ["2024-04-01", 11000]],
        "planned": [["2024-04-01", 9000]],
    }
    # $1.1 billion of personnel spending; 2023-24 has none published.
    assert staff["cost"]["nominal"][0]["points"] == [["2024-04-01", 100_000]]
    assert {ref["basis"]["label"] for ref in staff["cost"]["sources"]} == {
        "personnel spending per full-time equivalent"
    }
    assert staff["people"]["sources"][0]["basis"] is None  # people are not dollars
    assert staff["cost_note"] is None


def test_an_extreme_cost_is_shown_and_explained(staffed_government, export_pages):
    _, pages = export_pages()
    judges = pages["explore/federal/organizations/3"]["staff"]
    assert judges["people"]["nominal"][0]["points"] == [["2024-04-01", 20]]
    # $20 million for 20, where the middle of the three organizations is $120,000.
    assert judges["cost"]["nominal"][0]["points"] == [["2024-04-01", 1_000_000]]
    assert judges["cost"]["headline"].endswith("in 2024-25, against $120,000 at the middle organization")
    assert judges["cost_note"].startswith(
        "Unusually high in 2024-25: more than 2 times the middle organization ($120,000 in 2024-25)."
    )
    assert "judges" in judges["cost_note"]
    assert "Fewer than" not in judges["cost_note"]
    assert pages["explore/federal/organizations/2"]["staff"] is None
    missing = {row["step"]: row["text"] for row in pages["explore/federal/index"]["missing"]}
    assert missing["staff"].startswith("Staff figures cover 2023-24 to 2024-25.")


def test_only_a_year_without_staff_has_no_cost(tmp_path, staffed_government, export_pages):
    con = connect(tmp_path / "test.duckdb")
    con.execute("""
        INSERT INTO core.staffing
        SELECT 'federal', 'federal.infobase_staff', y || '-' || right((y + 1)::VARCHAR, 2), make_date(y, 4, 1),
            make_date(y + 1, 3, 31), 'Small Office', 'All', 'actual', fte, 'x'
        FROM (VALUES (2021, 0), (2022, 0.04), (2023, 4)) AS t(y, fte)""")
    con.execute("""
        INSERT INTO core.spending
            (level, source, fiscal_year, period_start, period_end, grain, organization, category, measure, amount)
        SELECT 'federal', source, y || '-' || right((y + 1)::VARCHAR, 2), make_date(y, 4, 1), make_date(y + 1, 3, 31),
            'year', 'Small Office', category, 'actual', 400000
        FROM (VALUES ('federal.infobase_org', NULL), ('federal.infobase_object', 'Personnel')) AS s(source, category),
            range(2021, 2024) AS t(y)""")
    con.close()
    _, pages = export_pages()
    staff = pages["explore/federal/organizations/4"]["staff"]
    assert staff["cost"]["nominal"][0]["points"] == [
        ["2022-04-01", 10_000_000],  # by the published 0.04, not by the rounded 0.0 that is shown
        ["2023-04-01", 100_000],
        ["2024-04-01", 120_000],
    ]
    assert "Fewer than 10 full-time equivalents in 2022-23 to 2023-24" in staff["cost_note"]
    assert "No figure for 2021-22" in staff["cost_note"]


def test_payees_add_up_program_by_program(staffed_government, export_pages):
    _, pages = export_pages()
    page = pages["explore/federal/payees/1"]
    (kind,) = page["kinds"]
    assert [year["fiscal_year"] for year in kind["years"]] == ["2007-08", "2008-09", "2024-25"]
    year = kind["years"][-1]
    assert year["amount"] == 13_012_000 == sum(row["amount"] for row in year["programs"])
    # Port A is paid under two programs and counts once.
    assert (year["payee_count"], year["unnamed"]) == (14, 5_000_000)
    harbour, fish, boats = year["programs"]
    # Two spellings of a program are one, called by its newest name.
    assert kind["programs"][harbour["program"]] == {"id": "harbour-grants", "name": "Harbour grants"}
    assert (harbour["amount"], harbour["unnamed"], harbour["payee_count"]) == (12_000_000, 5_000_000, 2)
    assert [(page["payees"][who], amount) for who, amount in harbour["payees"]] == [
        ("Port B", 4_000_000),
        ("Port A", 3_000_000),
    ]
    assert fish["unnamed"] is None
    assert (boats["payee_count"], len(boats["payees"])) == (12, 10)


def test_payment_lists_say_which_years_leave_out_small_payments(staffed_government, export_pages):
    _, pages = export_pages()
    (kind,) = pages["explore/federal/payees/1"]["kinds"]
    assert kind["trend"]["incomplete_before"] == "2009-04-01"
    assert "only payments of $100,000 or more" in kind["trend"]["events"][0]["text"]


def test_payments_are_summed_up_beside_the_spending(staffed_government, export_pages):
    _, pages = export_pages()
    ports = pages["explore/federal/organizations/1"]
    assert ports["payee_kinds"] == ["transfers"]
    assert ports["years"][-1]["records"][0] == {
        "kind": "transfers",
        "total_count": 14,
        "total_amount": 13_012_000,
        "rows": [],
    }
    assert ports["years"][-1]["amount"] == 1_000_000_000  # nothing is added to it
    assert pages["explore/federal/organizations/2"]["payee_kinds"] == []
    assert "explore/federal/payees/2" not in pages


def test_older_ontario_plans_are_the_estimates(tmp_path, export_pages):
    con = connect(tmp_path / "test.duckdb")
    con.execute(accountability.TABLES)
    con.execute("""
        INSERT INTO core.spending
            (level, source, fiscal_year, period_start, period_end, grain, organization, program, measure, amount)
        SELECT 'ontario', source, y || '-' || right((y + 1)::VARCHAR, 2), make_date(y, 4, 1), make_date(y + 1, 3, 31), grain,
            'Ministry of Farms', program, measure, amount
        FROM (VALUES
            ('ontario.ministry_statements', 2019, 'year', 'Crops', 'actual', 90e6),
            ('ontario.ministry_statements', 2019, 'year', NULL, 'actual', 20e6),
            ('ontario.ministry_statements', 2020, 'year', 'Crops', 'actual', 95e6),
            ('ontario.estimates', 2019, 'year', 'CROPS', 'budget', 100e6),
            ('ontario.estimates', 2020, 'year', 'Crops', 'budget', 1e6),
            ('ontario.fao_spending', 2020, 'year', 'Crops', 'budget', 80e6)
        ) AS t(source, y, grain, program, measure, amount)
        UNION ALL
        SELECT 'ontario', 'ontario.fao_spending', '2020-21', make_date(2020, 4, 1) + to_months(3 * q::INTEGER),
            make_date(2020, 7, 1) + to_months(3 * q::INTEGER) - INTERVAL 1 DAY, 'quarter', 'Ministry of Farms', 'Crops',
            'actual', 21e6 FROM range(4) AS t(q)""")
    con.execute("INSERT INTO core.organizations VALUES ('ontario', 'farms', 'Farms', NULL)")
    con.execute("""
        INSERT INTO core.organization_names (level, published_name, name_key, organization_id, relation)
        VALUES ('ontario', 'Ministry of Farms', 'farms', 'farms', 'same')""")
    con.close()
    _, pages = export_pages()
    before, after = pages["explore/ontario/organizations/farms"]["years"]
    # The whole ministry counts, with what the accounts give no program. Spelling does not matter.
    assert (before["plan"]["plan"], before["plan"]["actual"]) == (100_000_000, 110_000_000)
    assert before["programs"][0]["plan"]["gap"] == -10_000_000
    # A year with the accountability office's plan keeps that, beside the office's own count.
    assert (after["plan"]["plan"], after["plan"]["actual"]) == (80_000_000, 84_000_000)
