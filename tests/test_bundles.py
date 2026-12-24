"""The explore and accountability files, checked against export/schemas/ on small made-up data."""

import json
import re
import sys
from datetime import date

import jsonschema
import pytest
from referencing import Registry, Resource

import export.__main__ as exporter
from export.bundles import BUNDLES, SCHEMAS
from export.common import ROOT
from ingest import accountability
from ingest.common import connect

FOLDER = ROOT / "export" / "schemas"
CONTENTS = {path.name: json.loads(path.read_text(encoding="utf-8")) for path in FOLDER.glob("*.schema.json")}
REGISTRY = Registry().with_resources(
    [(name, Resource.from_contents(text)) for name, text in CONTENTS.items()]
)


def check(path, page):
    """Validate one file against the schema its path calls for."""
    schema = next(name for pattern, name in SCHEMAS if re.fullmatch(pattern, path))
    jsonschema.Draft202012Validator(CONTENTS[f"{schema}.schema.json"], registry=REGISTRY).validate(page)


@pytest.fixture
def export_bundles(tmp_path, monkeypatch, capsys):
    out = tmp_path / "out"

    def run():
        arguments = ["--db", str(tmp_path / "test.duckdb"), "--out", str(out), "--only", ",".join(BUNDLES)]
        monkeypatch.setattr(sys, "argv", ["export", *arguments])
        code = exporter.main()
        captured = capsys.readouterr()
        assert code == 0, captured.err
        pages = {
            path.relative_to(out).as_posix().removesuffix(".json"): json.loads(
                path.read_text(encoding="utf-8")
            )
            for path in out.rglob("*.json")
        }
        for name, page in pages.items():
            check(name, page)
        return captured.out.splitlines(), pages

    return run


def test_every_schema_is_valid_and_used():
    for text in CONTENTS.values():
        jsonschema.Draft202012Validator.check_schema(text)
    assert {f"{name}.schema.json" for _, name in SCHEMAS} | {"common.schema.json"} == set(CONTENTS)


def test_empty_database_gives_empty_files(tmp_path, export_bundles):
    connect(tmp_path / "test.duckdb").close()
    _, pages = export_bundles()
    assert pages["explore/federal/index"]["years"] is None
    assert pages["accountability/signals"]["initiatives"] is None
    assert pages["accountability/ridings"]["ridings"] is None
    assert pages["accountability/money-votes/toronto"]["items"] is None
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


def test_children_add_up_to_their_parent(small_government, export_bundles):
    _, pages = export_bundles()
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


def test_change_takes_out_inflation_and_plans_sit_beside_actuals(small_government, export_bundles):
    _, pages = export_bundles()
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


def test_each_year_names_its_own_minister_and_government(small_government, export_bundles):
    _, pages = export_bundles()
    before, now = pages["explore/federal/organizations/1"]["years"]
    assert [row["name"] for row in before["ministers"]] == ["Ann Early"]
    assert [row["name"] for row in now["ministers"]] == ["Bob Late"]
    governments = pages["explore/federal/years/2024-25"]["governments"]
    assert [(row["leader"], row["days_in_year"]) for row in governments] == [
        ("Pat First", 91),
        ("Sam Second", 274),
    ]


def test_records_of_a_renamed_organization_are_found(small_government, export_bundles):
    _, pages = export_bundles()
    records = pages["explore/federal/organizations/1"]["years"][-1]["records"]
    assert [(kind["kind"], kind["total_count"], kind["rows"][0]["name"]) for kind in records] == [
        ("contracts", 1, "Big Dig Inc.")
    ]


def test_signals_use_the_shared_thresholds(small_government, export_bundles):
    _, pages = export_bundles()
    found = {
        (row["id"], block["signal"]): block
        for row in pages["accountability/signals"]["initiatives"]
        for block in row["signals"]
    }
    # Dredging spent 30% over its plan and the department left 37.5% unspent. Docks was 2% over.
    assert set(found) == {("federal/1/dredging", "over_plan"), ("federal/1", "unspent")}
    over = found["federal/1/dredging", "over_plan"]
    assert (over["metric"], over["amount"]) == (0.3, 90_000_000)
    assert [year["fiscal_year"] for year in over["years"]] == ["2024-25"]


def test_contract_growth_is_dated_when_it_happened(tmp_path, small_government, export_bundles):
    con = connect(tmp_path / "test.duckdb")
    con.execute("""
        INSERT INTO core.contracts (level, source, contract_id, organization, vendor, contract_date, value, original_value) VALUES
            ('federal', 'federal.contracts', 'c2', 'Ports Canada', 'Crane Ltd.', DATE '2021-05-01', 50e6, 10e6)""")
    con.execute("""
        CREATE TABLE raw.federal_contracts AS SELECT * FROM (VALUES
            ('c2', 20211, 'C', 'r1', 10e6::DOUBLE, false), ('c2', 20223, 'A', 'r2', 15e6::DOUBLE, false),
            ('c2', 20241, 'A', 'r3', 50e6::DOUBLE, true)
        ) AS t(contract_id, quarter_key, instrument_type, reference_number, contract_value, is_latest)""")
    con.execute("ALTER TABLE raw.federal_contracts ADD COLUMN organization VARCHAR")
    con.close()
    _, pages = export_bundles()
    signals = {row["id"]: row for row in pages["accountability/signals"]["initiatives"]}
    growth = next(block for block in signals["federal/1"]["signals"] if block["signal"] == "contract_growth")
    assert (growth["metric"], growth["amount"]) == (4.0, 40_000_000)
    assert [(year["fiscal_year"], year["amount"]) for year in growth["years"]] == [
        ("2022-23", 5_000_000),
        ("2024-25", 35_000_000),
    ]
    assert growth["cases"][0]["award_year"] == "2021-22"


def test_grants_go_to_the_member_of_the_day(tmp_path, export_bundles):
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
            ('federal', 'x', 'g1', 'Port--Harbour (2013)', 'A', '2020-06-30', 100),
            ('federal', 'x', 'g2', 'Port--Harbour (2013)', 'B', '2020-09-01', 200),
            ('federal', 'x', 'g3', 'Port--Harbour (2013)', 'C', '2020-07-15', 400),
            ('federal', 'x', 'g4', 'Not Coded', 'D', '2020-09-01', 800),
            ('federal', 'x', 'g5', NULL, 'E', '2020-09-01', 1600),
            ('federal', 'x', 'g6', 'Port--Harbour (2013)', 'F', '2021-09-01', 3200)""")
    con.close()
    _, pages = export_bundles()
    page = pages["accountability/ridings"]
    (riding,) = page["ridings"]
    held = [(riding["members"][row["member"]]["name"], row["value"]) for row in riding["years"]]
    assert held == [("Ann Early", 100), ("Bob Late", 200)]
    outcomes = {row["outcome"]: row["grants"] for year in page["years"] for row in year["outcomes"]}
    assert outcomes == {
        "linked": 2,
        "no_member_that_day": 1,  # the seat was empty
        "riding_not_recognized": 1,
        "no_riding_stated": 1,
        "dated_after_publication": 1,
    }


def test_member_ballots_line_up_with_votes(tmp_path, export_bundles):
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
            ('ontario', 'x', '43-1/1', 'Ann', 'Blue', 'A', 'yes'), ('ontario', 'x', '43-1/1', 'Bob', 'Red', 'B', 'no'),
            ('ontario', 'x', '43-1/2', 'Ann', 'Blue', 'A', 'yes')""")
    accountability.load_money_votes(con)
    con.close()
    _, pages = export_bundles()
    page = pages["accountability/money-votes/ontario"]
    (item,) = page["items"]
    assert (item["kind"], item["fiscal_year"], item["votes"]) == ("appropriation", "2023-24", [0, 1])
    assert [vote["decides"] for vote in page["votes"]] == [True, False]
    assert {row["name"]: row["ballots"] for row in page["members"]} == {"Ann": "yy", "Bob": "n."}
    # A motion that does not say which year it funds is left without one.
    (motion,) = pages["accountability/money-votes/federal"]["items"]
    assert (motion["kind"], motion["fiscal_year"], motion["fiscal_year_basis"]) == ("estimates", None, None)
    assert page["votes"][0]["parties"][0] == {
        "party": "Blue",
        "yes": 1,
        "no": 0,
        "paired": 0,
        "absent": 0,
        "other": 0,
    }


def test_second_export_changes_nothing_and_stale_files_go(tmp_path, small_government, export_bundles):
    _, first = export_bundles()
    stale = tmp_path / "out" / "explore" / "federal" / "organizations" / "gone.json"
    stale.write_text("{}", encoding="utf-8")
    _, second = export_bundles()
    assert not stale.exists()
    assert second == first
    lines, _ = export_bundles()
    assert all(line.startswith("unchanged") for line in lines)


def test_fiscal_year_dates():
    assert accountability.fiscal_year_of(date(2024, 3, 31)) == "2023-24"
    assert accountability.fiscal_year_of(date(2024, 4, 1)) == "2024-25"
    assert accountability.fiscal_year_of(date(1999, 4, 1)) == "1999-00"
