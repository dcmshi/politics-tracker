"""A few loaders, run on tiny made-up files laid out like the published ones."""

from datetime import date
from decimal import Decimal

import openpyxl
import pytest

from ingest import federal, ontario, parliament, toronto


def test_federal_contracts_merges_an_amendment_into_its_contract(con, add_raw, rows):
    add_raw("contracts.csv", "canada_open_data", "contracts", "contracts.csv")
    federal.load_contracts(con)

    found = {row["vendor"]: row for row in rows(con, "SELECT * FROM core.contracts")}
    assert len(found) == 4  # five published rows, two of them the same contract

    # The latest report gives the value and wording; the award date stays.
    paving = found["Example Paving Incorporated"]
    assert paving["contract_id"] == "tc:C-2023-2024-Q1-00001"
    assert paving["organization"] == "Transport Canada"
    assert (paving["original_value"], paving["value"], paving["amendment_value"]) == (10000, 15000, 5000)
    assert (paving["contract_date"], paving["end_date"]) == (date(2023, 5, 1), date(2024, 12, 31))
    assert (paving["procurement_method"], paving["number_of_bids"]) == ("competitive", 3)
    assert paving["commodity_type"] == "services"

    software = found["Sample Software Ltd."]
    assert software["description"] == 'Licences, "annual"'
    assert software["procurement_method"] == "non_competitive"
    assert software["method_detail"] == "TN; limited tendering reason 05"
    assert software["end_date"] is None  # 9999-12-31 is a placeholder

    # Another department's contract with the same number stays separate.
    assert found["Test Lumber Co."]["value"] == 20000

    # Unreadable amount -> NULL; the method comes from the comments.
    old = found["Old Consulting"]
    assert old["value"] is None
    assert (old["procurement_method"], old["method_detail"]) == ("non_competitive", "from comments")

    assert con.execute(
        "SELECT count(*), count(*) FILTER (is_latest) FROM raw.federal_contracts"
    ).fetchone() == (5, 4)


def test_federal_small_contracts(con, add_raw, rows):
    add_raw("contractsa.csv", "canada_open_data", "contracts", "contractsa.csv")
    federal.load_small_contracts(con)
    found = {(r["year"], r["kind"]): r for r in rows(con, "SELECT * FROM raw.federal_small_contracts")}
    assert len(found) == 8  # two departments, four kinds each
    goods = found[2024, "goods"]
    assert (goods["organization"], goods["number"]) == ("Transport Canada", 34)
    assert (goods["original_value"], goods["amendment_value"]) == (Decimal("137159.94"), Decimal("7247.08"))
    cards = found[2024, "acquisition_card"]
    assert (cards["number"], cards["original_value"]) == (3717, Decimal("1756145.25"))
    assert cards["amendment_value"] is None
    assert (None, "service") in found  # published with the year 0


def test_federal_infrastructure_projects(con, raw_dir, rows):
    name = "project-list-liste-de-projets-bil.csv"
    path = raw_dir / "canada_open_data" / "infrastructure_projects" / name
    path.parent.mkdir(parents=True)
    columns = [
        "PROJECT_NUMBER",
        "PROJECT_TITLE",
        "PROGRAM_EN",
        "STANDARD_CATEGORY",
        "LOCATION",
        "REGION_CD",
        "APPROVED_DATE",
        "CONSTRUCTION_START_DATE",
        "CONSTRUCTION_END_DATE",
        "FEDERAL_CONTRIBUTION",
        "TOTAL_ELIGIBLE_COST",
        "ULTIMATE_RECIPIENT_EN",
        "ANNOUNCEMENT_DATE",
        "CONST_START_FORECAST_DATE",
        "CONST_END_FORECAST_DATE",
    ]
    shared = "Example Fund,Public Transit"
    projects = [
        f"1,Métro – Phase 1,{shared},Montréal,qc,2020-01-01,2021-01-01,2022-02-02,50.25,100.5,A,2020-02-01,2020-06-01,2021-12-31",
        f"2,\tBus lanes,{shared},Toronto,on,2020-01-01,2021-01-01,,10,20,B,2020-02-01,2020-06-01,2030-12-31",
        f"3,Bridge,{shared},Toronto,on,2020-01-01,,,10,20,C,2020-02-01,2029-06-01,",
    ]
    path.write_text("\n".join([",".join(columns), *projects]), encoding="cp1252")
    # The older extract beside it must not be added.
    path.with_name("project-list-with-forcast-dates-en.csv").write_text("Project Number\n1\n")

    federal.load_infrastructure_projects(con)
    metro, bus, bridge = rows(con, "SELECT * FROM core.infrastructure_projects ORDER BY project_id")
    assert metro == {
        "level": "federal",
        "source": "federal.infrastructure_projects",
        "project_id": "1",
        "title": "Métro – Phase 1",
        "category": "Public Transit",
        "program": "Example Fund",
        "organization": "Department of Housing, Infrastructure and Communities",
        "recipient": "A",
        "municipality": "Montréal",
        "province": "QC",
        "district": None,
        "latitude": None,
        "longitude": None,
        "status": "Complete",
        "start_date": date(2021, 1, 1),
        "end_date": date(2022, 2, 2),
        "total_cost": Decimal("100.50"),
        "government_contribution": Decimal("50.25"),
        "source_file": name,
    }
    # Without an actual date, the forecast is used.
    assert (bus["title"], bus["status"], bus["end_date"]) == (
        "Bus lanes",
        "Under construction",
        date(2030, 12, 31),
    )
    assert (bridge["status"], bridge["start_date"], bridge["end_date"]) == (
        "Planning",
        date(2029, 6, 1),
        None,
    )


def test_toronto_development_incentives(con, raw_dir, rows):
    for program, folder, row in (
        ("EDGE", "economic_development_incentives", "1,1 Example Rd,Sample Foods,TBD,61409,No,Manufacturing"),
        ("IMIT", "imit_incentives", '1,2 Example St,"Sample, Inc.",2018,930443,Yes,Office'),
    ):
        path = raw_dir / "toronto_open_data" / folder / f"{program} Recipients.csv"
        path.parent.mkdir(parents=True)
        header = (
            f"_id,Approved {program} Property,Registered Property Owner,First Year of Grant Period,"
            f"Proposed Total Gross Floor Area (sq.ft.),Is the site considered a Brownfield?,{program} Eligible Use"
        )
        path.write_bytes(f"{header}\r\n{row}\n".encode())
    toronto.load_development_incentives(con)
    edge, imit = rows(con, "SELECT * FROM raw.toronto_development_incentives")
    assert (edge["program"], edge["first_year"], edge["is_brownfield"]) == ("EDGE", None, False)
    assert (imit["owner"], imit["first_year"], imit["floor_area_sq_ft"]) == ("Sample, Inc.", 2018, 930443)
    # The lists give no amounts, so they are not grants.
    assert con.execute("SELECT count(*) FROM core.grants").fetchone() == (0,)


def test_commons_votes(con, add_raw, rows):
    add_raw("votes.xml", "parliament", "votes", "45-1.xml")
    parliament.load_votes(con)
    first, second = rows(con, "SELECT * FROM core.votes ORDER BY vote_id")
    assert first == {
        "level": "federal",
        "source": "parliament.votes",
        "vote_id": "45-1/1",
        "body": "House of Commons",
        "session": "45-1",
        "vote_date": date(2025, 6, 4),
        "vote_date_end": None,
        "likely_date": None,
        "likely_date_end": None,
        "date_found_by": None,
        "subject": "Example motion",
        "bill_number": "C-2",
        "result": "Agreed To",
        "yeas": 170,
        "nays": 160,
        "source_file": "data/raw/parliament/votes/45-1.xml",
    }
    # Blank totals and bill numbers are unknown, not zero or "".
    assert (second["vote_id"], second["bill_number"], second["yeas"], second["nays"]) == (
        "45-1/2",
        None,
        None,
        None,
    )


def test_commons_expenses(con, add_raw, rows):
    add_raw("members-summary-2026-1.csv", "commons_expenses", "summary", "members-summary-2026-1.csv")
    parliament.load_commons_expenses(con)
    found = {(r["person_name"], r["category"]): r for r in rows(con, "SELECT * FROM core.expenses")}
    assert len(found) == 8
    pay = found["Example, Right Hon. Alex", "staff_salaries"]
    assert (pay["amount"], pay["role"], pay["district"]) == (50000.25, "mp", "Sample Riding")
    # File 2026-1 is the first quarter of the fiscal year ENDING in 2026.
    assert (pay["period_start"], pay["period_end"]) == (date(2025, 4, 1), date(2025, 6, 30))
    assert found["Example, Right Hon. Alex", "hospitality"]["amount"] == -75.5
    assert found["Vacant", "staff_salaries"]["role"] == "other"
    assert con.execute(
        "SELECT first_name, last_name FROM raw.commons_member_expenses WHERE person_name LIKE 'Example%'"
    ).fetchone() == ("Alex", "Example")


def test_sunshine_list(con, add_raw, rows):
    # The older release must be ignored, not added to the newer one.
    for release in ("2024-03-22", "2024-03-28"):
        add_raw("sunshine-2023.csv", "ontario_sunshine", "2023", f"tbs-pssd-compendium-2023-en-{release}.csv")
    ontario.load_public_salaries(con)
    seconded, manager = rows(con, "SELECT * FROM core.public_salaries ORDER BY last_name")
    assert manager == {
        "level": "ontario",
        "source": "ontario.public_salaries",
        "year": 2023,
        "sector": "Crown Agencies",
        "employer": "Example Agency",
        "last_name": "Sample",
        "first_name": "Alex",
        "job_title": "Manager",
        "salary": Decimal("123456.78"),
        "benefits": 1200.5,
        "source_file": "tbs-pssd-compendium-2023-en-2024-03-28.csv",
    }
    assert (seconded["sector"], seconded["employer"]) == ("Seconded to Ministries", "Example Hospital")


@pytest.mark.parametrize(
    ("text", "amount"),
    [
        ("$1,234.50", 1234.5),
        ("(1,234)", -1234),
        ("$128,059,85", 128059.85),  # a published typo
        (" 5 ", 5),
        ("-", None),
        ("N/A", None),
        ("", None),
        (None, None),
        (7.5, 7.5),
    ],
)
def test_ontario_money(text, amount):
    assert ontario.money(text) == amount


@pytest.mark.parametrize(
    "load",
    [
        federal.load_contracts,
        federal.load_small_contracts,
        federal.load_infrastructure_projects,
        toronto.load_development_incentives,
        parliament.load_votes,
        ontario.load_public_salaries,
    ],
)
def test_loader_without_files_says_so_and_writes_nothing(con, raw_dir, capsys, load):
    load(con)
    assert "skipped" in capsys.readouterr().out
    assert con.execute("SELECT count(*) FROM core.load_log").fetchone() == (0,)


def test_toronto_capital_pipeline_turns_price_ranges_into_amounts(con, raw_dir, rows):
    folder = raw_dir / "toronto_open_data" / "capital_project_pipeline"
    folder.mkdir(parents=True)
    columns = [
        "Name and Construction Contract Number",
        "Type of Work",
        "Scope of Work: Detailed Description",
        "Delivery Division",
        "Project Owner (Division)",
        "Target Sourcing Year",
        "Target Award Year",
        "Sourcing Type",
        "Estimated Range",
        "Estimated Contract Term (Months)",
    ]
    lines = [
        ",".join(columns),
        "Pump - 26-01,Construction,New pump,Engineering and Construction Services,Toronto Water,2026,2027,RFT,$5M to $50M,18",
        "Plant - 26-02,Construction,New plant,Toronto Water,Toronto Water,2026,TBD,RFT,Over $50M,41",
    ]
    (folder / "Capital Project Pipeline.csv").write_text("\n".join(lines), encoding="utf-8")
    toronto.load_capital_pipeline(con)
    pump, plant = rows(con, "SELECT * FROM raw.toronto_capital_pipeline ORDER BY title DESC")
    assert (pump["estimate_low"], pump["estimate_high"], pump["award_year"]) == (5_000_000, 50_000_000, 2027)
    assert pump["delivery_division"] == "Engineering & Construction Services"
    assert (plant["estimate_low"], plant["estimate_high"], plant["award_year"]) == (50_000_000, None, None)


def test_federal_staff_by_program(con, rows):
    con.execute("CREATE TABLE raw.infobase_votes AS SELECT 7 AS org_id, 'Farms Department ' AS org_name")
    con.execute("""
        CREATE TABLE raw.infobase_programs AS SELECT * FROM (VALUES
            (1, 2024, 'program', 'Crop Insurance '), (1, 2023, 'program', 'Crop Support')
        ) AS t(id, year, type, name_en)""")
    con.execute("""
        CREATE TABLE raw.infobase_programs_ftes AS SELECT * FROM (VALUES
            (2010, 7, 1, 'AA', 9.0, NULL), (2023, 7, 1, 'AA', 40.5, 42.0), (2024, 7, 1, 'AA', NULL, 44.0),
            (2023, 7, 2, 'BB', 3.0, NULL)
        ) AS t(year, organization_id, program_id, program_code, fte, fte_planned_1)""")
    federal._load_staff(con)
    found = rows(con, "SELECT * FROM core.staffing ORDER BY fiscal_year, program, measure")
    # 2010-11 is left out, a year without a result has only its plan, and each year has its own names.
    assert [(row["fiscal_year"], row["program"], row["measure"], float(row["fte"])) for row in found] == [
        ("2023-24", "BB", "actual", 3.0),
        ("2023-24", "Crop Support", "actual", 40.5),
        ("2023-24", "Crop Support", "planned", 42.0),
        ("2024-25", "Crop Insurance", "planned", 44.0),
    ]
    assert {row["organization"] for row in found} == {"Farms Department"}
    assert (found[0]["period_start"], found[0]["period_end"]) == (date(2023, 4, 1), date(2024, 3, 31))


# --- Toronto workbooks ----------------------------------------------------------------


@pytest.fixture
def add_workbook(raw_dir):
    """Save a workbook of {sheet: rows}; a sheet called "Hidden" is hidden."""

    def add(name, file_name, sheets):
        book = openpyxl.Workbook()
        book.remove(book.worksheets[0])
        for title, lines in sheets.items():
            sheet = book.create_sheet(title)
            sheet.sheet_state = "hidden" if title == "Hidden" else "visible"
            for line in lines:
                sheet.append(line)
        path = raw_dir / "toronto_open_data" / name / file_name
        path.parent.mkdir(parents=True, exist_ok=True)
        book.save(path)

    return add


def charges(total):
    return {
        "Hidden": [["Cost Center"], ["XR2120", "January", 5, 5, 5]],
        "Publishing Dataset": [
            ["City of Toronto Development Charge Revenue"],
            [],
            ["YEAR", "MONTH", "GROSS AMOUNT*", "REFUNDS", "NET AMOUNT"],
            [2022, "January", 100.5, 20, 80.5],
            [2022, "February", 50, None, 50],
            [None, None, 150.5, 20, total],
        ],
    }


def test_toronto_development_charges_are_revenue(con, rows, add_workbook):
    add_workbook("development_charge_revenues", "dc-revenues-2022.xlsx", charges(130.5))
    toronto.load_development_charges(con)
    found = rows(con, "SELECT * FROM core.spending ORDER BY period_start")
    assert [(row["measure"], row["grain"], row["amount"]) for row in found] == [
        ("revenue", "month", Decimal("80.50")),
        ("revenue", "month", 50),
    ]
    assert (found[1]["period_start"], found[1]["period_end"]) == (date(2022, 2, 1), date(2022, 2, 28))


def test_toronto_development_charges_must_add_up(con, add_workbook):
    add_workbook("development_charge_revenues", "dc-revenues-2022.xlsx", charges(999.5))
    with pytest.raises(ValueError, match="do not add up"):
        toronto.load_development_charges(con)


def test_toronto_return_stays_out_of_the_standard_tables(con, rows, add_workbook):
    add_workbook(
        "fir_revenues_and_expenses",
        "2024-sch10-revenues-sch40-expenses.xlsx",
        {
            "Revenue": [
                ["", "STATEMENT OF OPERATIONS", "", "Own Purposes Revenue"],
                ["", "", "", 1],
                ["0299", "  Taxation", " ", 5000.25],
                ["1893", "Other", "Capital Recoveries", 80],
                ["1420", "Licences", "", ""],
            ],
            "Expenses": [
                ["", "", "Salaries", "Amortization"],
                ["", "", 1, 16],
                ["0240", "Governance", 7, 3],
            ],
        },
    )
    toronto.load_fir_return(con)
    found = rows(con, "SELECT * FROM raw.toronto_fir_return ORDER BY schedule, line, column_number")
    assert [
        (r["year"], r["schedule"], r["line"], r["label"], r["column_number"], float(r["amount"]))
        for r in found
    ] == [
        (2024, "10", "0299", "Taxation", 1, 5000.25),
        (2024, "10", "1893", "Other - Capital Recoveries", 1, 80),
        (2024, "40", "0240", "Governance", 1, 7),
        (2024, "40", "0240", "Governance", 16, 3),
    ]
    # The Province's copy of the same return is the one in core.spending.
    assert con.execute("SELECT count(*) FROM core.spending").fetchone() == (0,)
