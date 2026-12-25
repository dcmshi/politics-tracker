"""Loaders of core.finances, core.counts and core.attendance, on tiny made-up files."""

import csv
import io
import zipfile
from pathlib import Path

import lxml.html
import openpyxl
import pytest

from export.sources import BASES, SOURCES
from ingest import city_finances, federal_finances, government_finances, ontario_finances

QUERIES = Path(__file__).parents[1] / "export" / "queries"


@pytest.fixture
def write(raw_dir):
    """Write a CSV where a spider would have saved it."""

    def write_csv(path, rows, encoding="utf-8"):
        target = raw_dir / path
        target.parent.mkdir(parents=True, exist_ok=True)
        text = io.StringIO(newline="")
        csv.writer(text).writerows(rows)
        target.write_bytes(text.getvalue().encode(encoding))
        return target

    return write_csv


@pytest.fixture
def lines(con, rows):
    """{(year, item, detail): amount} of one source in core.finances."""

    def read(source, where="true"):
        found = rows(con, f"SELECT * FROM core.finances WHERE source = '{source}' AND {where}")
        assert {row["basis"] for row in found} <= {SOURCES[source]["basis"]}  # as the site prints it
        return {(row["fiscal_year"], row["item"], row["detail"]): float(row["amount"]) for row in found}

    return read


def page(*tables):
    """A page with these tables, each a list of rows."""
    html = "".join(
        "<table>"
        + "".join("<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in table)
        + "</table>"
        for table in tables
    )
    return lxml.html.fromstring(f"<html><body>{html}</body></html>")


# --- Whole governments ------------------------------------------------------------------


def test_reference_table_joins_headings_and_carries_the_unit():
    sheet = openpyxl.Workbook().active
    assert sheet is not None
    for row in (
        [None, "Table 13"],
        [None, "Public debt charges"],
        [None, None, "Gross public", "Charges as a"],
        [None, "Year", "debt charges(1)", "percentage of revenues"],
        [None, None, "(millions of dollars)", "(per cent)"],
        [None, "1966-67", 1182, 11.8],
        [None, "2025-26", 53541, 10.2],
        [None, "(1) A note about 2019-20."],
    ):
        sheet.append(row)
    title, found = government_finances.reference_table(sheet)
    assert title == "Public debt charges"
    assert found[0] == {
        "fiscal_year": "1966-67",
        "item": "Gross public debt charges",
        "unit": "millions of dollars",
        "value": 1182,
    }
    assert found[-1]["item"] == "Charges as a percentage of revenues"
    assert found[-1]["unit"] == "per cent"
    assert len(found) == 4  # the note is not a year


def statcan_zip(raw_dir, folder, header, body):
    target = raw_dir / "statcan" / folder / "123-eng.zip"
    target.parent.mkdir(parents=True)
    text = io.StringIO(newline="")
    csv.writer(text).writerows([header, *body])
    with zipfile.ZipFile(target, "w") as archive:
        archive.writestr("123.csv", text.getvalue())
        archive.writestr("123_MetaData.csv", "")


def test_government_accounts_drop_the_repeated_revenue_and_keep_balances(con, raw_dir, lines):
    header = [
        "REF_DATE",
        "GEO",
        "Public sector components",
        "Display value",
        "Statement of operations and balance sheet",
    ]
    header += ["VALUE", "SCALAR_ID", "SYMBOL"]
    who = "Consolidated Canadian general government"
    statcan_zip(
        raw_dir,
        "all_governments_finance",
        header,
        [
            ["2025", "Canada", who, "Stocks", "Revenue [1]", "10", "6", "p"],
            ["2025", "Canada", who, "Transactions and other economic flows", "Revenue [1]", "10", "6", "p"],
            ["2025", "Canada", who, "Stocks", "Liabilities [63]", "300", "6", "p"],
            [
                "2025",
                "Canada",
                who,
                "Transactions and other economic flows",
                "Liabilities [63]",
                "5",
                "6",
                "p",
            ],
            ["2025", "Quebec", who, "Stocks", "Revenue [1]", "4", "6", "p"],
        ],
    )
    government_finances.load_accounts(con)
    source = "government_finances.consolidated"
    assert lines(source, "kind = 'flow'") == {
        ("2025-26", "Revenue", None): 10e6,
        ("2025-26", "Liabilities", None): 5e6,
    }
    assert lines(source, "kind = 'balance'") == {("2025-26", "Liabilities", None): 300e6}
    assert con.execute("SELECT DISTINCT level, period_end::VARCHAR FROM core.finances").fetchall() == [
        ("all", "2026-03-31")
    ]


def test_debt_line_named_twice_is_told_apart(con, raw_dir, lines):
    header = ["REF_DATE", "GEO", "Central government debt", "COORDINATE", "VALUE", "SCALAR_ID", "SYMBOL"]
    statcan_zip(
        raw_dir,
        "central_government_debt",
        header,
        [
            ["2026-09", "Canada", "B. Net debt, (C - D)", "1.2", "90", "6", ""],
            ["2026-09", "Canada", "Derivatives", "1.31", "5", "6", ""],
            ["2026-09", "Canada", "Derivatives", "1.32", "1", "6", ""],
        ],
    )
    government_finances.load_federal_debt(con)
    assert lines("government_finances.federal_debt") == {
        ("2026-27", "Net debt", None): 90e6,
        ("2026-27", "Derivatives", "Liabilities"): 5e6,
        ("2026-27", "Derivatives", "Financial assets"): 1e6,
    }


# --- Federal ------------------------------------------------------------------------------


def test_tax_measures_have_one_total_each_and_unknown_stays_unknown(con, raw_dir, lines):
    book = openpyxl.Workbook()
    sheet = book.active
    assert sheet is not None
    sheet.append(
        ["MEASURE", "GROUP", "SUBJECT", "CATEGORY", "TAX", "DETAILS", "2020", "2021", "2022", "2023"]
    )
    group = ["Tax expenditure", "Business", "Structural", "PIT/CIT"]
    sheet.append(["Credit A", *group, "Personal income tax", "10", "–", "X", "n.a."])
    sheet.append(["Credit A", *group, "Total – personal income tax", "10", "–", "X", "n.a."])
    sheet.append(["Credit A", *group, "Total", "1,500", "S", "X", "20"])
    sheet.append(["Credit B", *group, None, "7", "7", "7", "7"])
    path = raw_dir / "reports" / "federal_tax_expenditures" / "taxexp-depfisc-22-eng.xlsx"
    path.parent.mkdir(parents=True)
    book.save(path)
    federal_finances.load_tax_expenditures(con)
    source = "federal_finances.tax_expenditures"
    totals = lines(source, "is_total")
    assert totals["2020", "Credit A", "Total"] == 1500e6
    assert ("2021", "Credit A", "Total") not in totals  # "S" is an amount too small to print
    assert ("2022", "Credit A", "Total") not in totals  # "X" is withheld
    assert totals["2020", "Credit B", None] == 7e6
    assert lines(source, "is_total AND fiscal_year = '2020'").keys() == {
        ("2020", "Credit A", "Total"),
        ("2020", "Credit B", None),
    }
    assert {key[0] for key in lines(source, "measure = 'planned'")} == {"2021", "2022", "2023"}


LOSS_HEADER = [
    "Fscl-yr_Ex-fin",
    "Loss-ID_ID-perte",
    "Yr-loss-rptd_Ex-fin-perte-rppt",
    "Loss-type_Type-perte_eng",
]
LOSS_HEADER += [
    "Incdt-type_Type-incdt_eng",
    "Dept-name_Nom-min_eng",
    "Incdnt-desc_Desc-incdnt_eng",
    "Loss-nbr_No-pertes",
]
LOSS_HEADER += list(federal_finances.LOSS_AMOUNTS.values())


def test_loss_is_counted_only_in_the_year_it_was_reported(con, write, lines):
    loss = ["1", "", "Losses of public property", "Theft", "Example Agency", "Laptop", "1"]
    write(
        "canada_open_data/public_accounts_losses/losses.csv",
        [
            LOSS_HEADER,
            ["2023/2024", *loss, "1000", "0", "400", "600"],
            ["2024/2025", "1", "2023/2024", *loss[2:], "1000", "600", "400", "0"],
        ],
    )
    federal_finances.load_losses(con)
    found = lines("federal_finances.losses", "item = 'Loss'")
    assert found == {("2023-24", "Loss", "Theft"): 1000}
    assert con.execute("SELECT count(*) FROM raw.federal_losses").fetchone() == (2,)


def test_names_of_people_paid_for_claims_are_not_loaded(con, write, lines):
    header = ["Fscl-yr_Ex-fin", "Dept-name_Nom-min_eng", "Claim-type_Type-reclamation_eng"]
    header += ["Holder-in-trust_Detenteur-en-fiducie_eng", "Payee_Beneficiaire_eng", "Amount_Montant"]
    write(
        "canada_open_data/public_accounts_claims/claims-2026.csv",
        [
            header,
            [
                "2025/2026",
                "Example Agency",
                "Vehicle accident",
                "Example LLP in trust for",
                "Someone Private",
                "250",
            ],
            ["2025/2026", "Example Agency", "Vehicle accident", "", "Someone Private", "Amount withheld"],
        ],
    )
    federal_finances.load_settlements(con)
    assert lines("federal_finances.settlements") == {("2025-26", "Claims settled", None): 250}
    stored = con.execute("SELECT * FROM raw.federal_settlements").fetchall()
    assert len(stored) == 2
    assert "Private" not in str(stored) and "LLP" not in str(stored)


def test_totals_of_small_contracts_are_not_contractors(con, write, rows):
    header = [
        "Fscl-yr_Ex-fin",
        "Dept-name_Nom-min_eng",
        "Contractor-details_Details-entrepr_eng",
        "Proj-desc_eng",
    ]
    header += ["Contract-amt_Mnt-contrat", "Xpnd-current-yr_Dep-ex-courant", "Xpnd-to-date_Dep-a-jour"]
    who = [
        "Example Builders Inc",
        "Contracts under $250,000 and cost plus contracts under $25,000 (12)",
        "Contracts for other government departments (3)",
    ]
    body = [
        ["2025/2026", "Example Agency", name, "Roof", "900", str(paid), "500"]
        for name, paid in zip(who, (5, 3, 2), strict=True)
    ]
    write("canada_open_data/public_accounts_land_and_buildings/atbt-albw-2026.csv", [header, *body])
    federal_finances.load_property_and_equipment(con)
    paid = {row["payee"]: float(row["amount"]) for row in rows(con, "SELECT * FROM core.payments")}
    assert paid == {"Example Builders Inc": 5, "Accounts under $250,000": 3, None: 2}


def test_main_estimates_are_checked_against_the_printed_total(write):
    header = ["Organization", "Personnel", "Less: Revenues and other reductions", "Total"]
    good = [
        ["2023–24 ESTIMATES"],
        header,
        ["Example Agency", "1,000", "100", "900"],
        ["Total", "1,000", "100", "900"],
    ]
    path = write(
        "canada_open_data/main_estimates_2023_24/budgetary-expenditures-standard-object.csv", good, "cp1252"
    )
    found = list(federal_finances.main_estimates_rows(path, "2023-24"))
    assert [(row["item"], row["amount"]) for row in found] == [
        ("Personnel", 1000),
        ("Less: Revenues and other reductions", -100),
    ]
    path = write(
        "canada_open_data/main_estimates_2023_24/budgetary-expenditures-standard-object.csv",
        [*good[:-1], ["Total", "", "", "950"]],
    )
    with pytest.raises(ValueError, match="add up to 900, not 950"):
        list(federal_finances.main_estimates_rows(path, "2023-24"))


def test_main_estimates_by_purpose_leave_out_loans(write):
    year = "2026–27 Main Estimates"
    header = [
        "",
        "2024–25 Expenditures",
        "2025–26 Main Estimates",
        f"{year} Operating",
        f"{year} Transfer Payments",
        f"{year} Total",
    ]
    path = write(
        "canada_open_data/main_estimates_2026_27/expenditures-purpose.csv",
        [
            ["Table 1. Expenditures by Purpose-Budgetary"],
            header,
            ["Example Agency", "", "", "", "", ""],
            ["Safe roads", "1", "2", "30", "70", "100"],
            ["Total", "1", "2", "30", "70", "100"],
            ["Table 2. Expenditures by Purpose-Non-Budgetary"],
            header,
            ["Example Agency", "", "", "", "", ""],
            ["Loans", "1", "2", "999", "", ""],
        ],
    )
    found = list(federal_finances.main_estimates_rows(path, "2026-27"))
    assert [(row["item"], row["detail"], row["amount"]) for row in found] == [
        ("Safe roads", "Operating", 30),
        ("Safe roads", "Transfer payments", 70),
    ]


# --- Ontario --------------------------------------------------------------------------------


def test_standard_accounts_skip_the_same_money_under_sub_items():
    table = page(
        [
            ["Vote-item number", "Standard account by item and sub-items", "Amount $", "Amount $"],
            ["Operating expense", ""],
            ["301-1", "Ministry Administration", "", ""],
            ["", "Salaries and wages", "", "100"],
            ["", "Transfer payments", "", ""],
            ["", "Grant one", "30", ""],
            ["", "Grant two", "20", "50"],
            ["", "Subtotal", "", "150"],
            ["", "Less: Recoveries", "", "10"],
            ["", "Total operating expense to be voted", "", "140"],
            ["", "Sub-items:", "", ""],
            ["", "Salaries and wages", "100", ""],
            ["", "Total operating expense to be voted", "", "140"],
            ["Statutory", "Minister's salary", "", "5"],
        ]
    ).xpath("//table")[0]
    [(lines, total)] = ontario_finances.standard_accounts(table)
    assert total == 140 == sum(line["amount"] for line in lines)
    assert [(line["account"], line["detail"]) for line in lines] == [
        ("Salaries and wages", None),
        ("Transfer payments", "Grant one"),
        ("Transfer payments", "Grant two"),
        ("Recoveries", None),
    ]
    assert {line["section"] for line in lines} == {"Operating expense"}


def revenue_page(total):
    taxes = [[f"Taxation Revenue - Tax {number}", "10", "11", "1"] for number in range(20)]
    company = ["Income from Government Business Enterprises - Example Lottery", "5", "\u2015", "(5)"]
    sums = [["Taxation Revenue - Total", "200", "220", "20"], company, ["Total Revenue", "205", total, "15"]]
    return page([["Item", "Plan", "Outlook", "Change"], *taxes, *sums, ["Note: rounded.", "", "", ""]])


def test_quarterly_revenue_adds_up_or_stops():
    found = ontario_finances.revenue_rows(revenue_page("220"))
    assert len(found) == 21
    assert found[-1] == {
        "revenue_group": "Income from government businesses",
        "item": "Example Lottery",
        "plan": 5,
        "outlook": 0,
    }
    with pytest.raises(ValueError, match="outlook"):
        ontario_finances.revenue_rows(revenue_page("300"))


def test_school_board_lines_keep_one_name_over_the_years(con, write, lines):
    header = [
        "Cell Name:",
        "Area:",
        "Period:",
        "Year:",
        "Cycle:",
        "Account:",
        "Category:",
        "SubCategory:",
        "Example DSB",
    ]
    area = "Sch. 01.1: Consolidated Statement of Operations"
    for year, name, budget in (
        ("2019-20", "Total Instruction Expenses", "Budget"),
        ("2024-25", "Instruction Expenses Total:", "Budget (Restated)"),
    ):
        start = ["X1", area, "Y", year, "F", "Operations"]
        write(
            f"ontario_open_data/school_board_finances/efis_{year}.csv",
            [
                header,
                [*start, name, budget, "90"],
                [*start, name, "Current Year Actual", "100"],
                [*start, name, "Prior Year Actual", "80"],
                ["X2", "Sch. 99: Not kept", "Y", year, "F", "Other", "Other", "Budget", "1"],
            ],
        )
    ontario_finances.load_school_board_finances(con)
    source = "ontario_finances.school_board_finances"
    assert lines(source, "measure = 'actual'") == {
        (year, "Instruction Expenses", None): 100 for year in ("2019-20", "2024-25")
    }
    assert set(lines(source, "measure = 'budget'").values()) == {90}


def test_only_grants_for_earlier_years_are_kept_of_the_schedule_of_revenue(con, write, lines):
    header = ["Cell Name:", "Area:", "Period:", "Year:", "Cycle:", "Account:", "Category:", "SubCategory:", "Example DSB"]  # fmt: skip
    start = ["X1", "Sch. 09: Revenues", "Y", "2023-24", "F", "Total Revenues"]
    write(
        "ontario_open_data/school_board_finances/efis_2023-24.csv",
        [
            header,
            [*start, "Grant Adjustments", "No SubCategory", "90"],
            [*start, "Prior Years Grant Adjustments 1", "No SubCategory", "90"],
            [*start, "Remark", "No SubCategory", "line 8.30 of table 9, as asked by A Person"],
        ],
    )
    ontario_finances.load_school_board_finances(con)
    assert lines("ontario_finances.school_board_finances") == {
        ("2023-24", "Grants for earlier years", None): 90
    }
    kept = con.execute("SELECT DISTINCT category FROM raw.ontario_school_board_finances").fetchall()
    assert kept == [("Grant Adjustments",)]


# --- Toronto --------------------------------------------------------------------------------


def test_municipal_returns(con, raw_dir, lines, rows):
    header = "MARSYEAR,ASSESSMENT_CODE,MUNICIPALITY_DESC,TIER_CODE,SCHEDULE_DESC,SCHEDULE_LINE_DESC,SCHEDULE_COLUMN_DESC,SLC,AMOUNT,VALUE_TEXT"
    cells = [
        ("1999", "slc.26A.L0210.C01.04", "Commercial", "Municipal Taxes", "70", ""),
        ("1999", "slc.26A.L0215.C01.04", "Commercial new construction", "Municipal Taxes", "30", ""),
        ("1999", "slc.26A.L1210.C01.04", "Commercial", "Municipal Taxes", "5", ""),  # payments in lieu
        ("1999", "slc.26A.L9199.C01.04", "TOTAL before Adj.", "Municipal Taxes", "100", ""),
        ("1999", "slc.76X.L000A.C01.01", "Companies", "", "", "Example Hydro"),
        ("1999", "slc.76X.L1020.C01.01", "Dividends paid", "", "60", ""),
        ("1999", "slc.80A.L0210.C01.01", "Fire", "Full-Time Funded Positions", "9", ""),
        ("1999", "slc.80A.L0211.C01.01", "Uniform", "Full-Time Funded Positions", "7", ""),
        ("0100", "slc.02X.L0020.C01.02", "Name", "", "", "A Treasurer"),
        ("0100", "slc.10X.L0299.C01.01", "Taxation", "", "3", ""),
    ]
    text = "\n".join(
        [
            header,
            *(
                f'2024,"{who}","Town",LT,"S","{line}","{column}","{slc}",{amount},"{words}"'
                for who, slc, line, column, amount, words in cells
            ),
        ]
    )
    target = raw_dir / "page_links" / "ontario_fir" / "fir_data_2024.zip"
    target.parent.mkdir(parents=True)
    for name in ("fir_data_2024.zip", "fir_data_2008.zip"):  # the older one is not read
        with zipfile.ZipFile(target.with_name(name), "w") as archive:
            archive.writestr("data.csv", text)
    city_finances.load_municipal_returns(con)

    assert lines("city_finances.property_tax") == {
        ("2024", "Commercial", "City"): 100,
        ("2024", "Total", "City"): 100,
    }
    assert lines("city_finances.companies") == {("2024", "Dividends paid to the City", None): 60}
    assert [
        (row["item"], row["is_total"]) for row in rows(con, "SELECT * FROM core.counts ORDER BY item")
    ] == [("Fire", False), ("Uniform", True)]
    stored = rows(con, "SELECT * FROM raw.fir_municipalities")
    assert {row["municipality_code"] for row in stored} == {"1999", "0100"}
    assert "A Treasurer" not in str(stored)


def test_attendance_reads_both_layouts(con, write, rows):
    folder = "toronto_open_data/council_attendance/"
    record = [
        "1",
        "2022-2026",
        "Example",
        "Member",
        "City Council",
        "3",
        "2026-07-30",
        "Morning",
        "9:30",
        "Y",
    ]
    write(
        f"{folder}old.csv",
        [
            [
                "_id",
                "Term",
                "FirstName",
                "LastName",
                "Committee",
                "MTGNum",
                "SessionDate",
                "SessionType",
                "S",
                "Present",
            ],
            record,
        ],
    )
    new = [
        "_id",
        "Term",
        "First Name",
        "Last Name",
        "Committee",
        "MTG #",
        "Session Date",
        "Session Type",
        "S",
        "Present",
    ]
    write(f"{folder}new.csv", [new, [*record[:7], "Afternoon", "13:30", "N"]])
    city_finances.load_attendance(con)
    found = rows(con, "SELECT * FROM core.attendance ORDER BY session_type")
    assert [(row["person_name"], row["meeting"], row["present"]) for row in found] == [
        ("Example Member", "3", False),
        ("Example Member", "3", True),
    ]


# --- Descriptions and queries -----------------------------------------------------------------

MODULES = (government_finances, federal_finances, ontario_finances, city_finances)


@pytest.mark.parametrize("module", MODULES)
def test_every_source_is_described(module):
    """Each source name a loader writes has a name, a link and a licence on the About page."""
    text = Path(module.__file__).read_text(encoding="utf-8")
    prefix = module.__name__.removeprefix("ingest.")
    described = {key for key in SOURCES if key.startswith(f"{prefix}.")}
    assert described
    for key in described:
        assert key.split(".")[1] in text
        assert SOURCES[key]["basis"] is None or SOURCES[key]["basis"] in BASES


@pytest.mark.parametrize("query", sorted(path.name for path in QUERIES.glob("finances_*.sql")))
def test_query_runs_on_an_empty_database(con, query):
    text = (QUERIES / query).read_text(encoding="utf-8")
    # The one of these tables that no core table repeats.
    con.execute(
        "CREATE TABLE raw.fiscal_reference_tables (fiscal_year VARCHAR, table_number INTEGER, item VARCHAR, value DOUBLE)"
    )
    every = {"source": "city_finances.debt", "statement": None}
    params = {name: value for name, value in every.items() if f"${name}" in text}
    assert con.execute(text, params).fetchall() == []
