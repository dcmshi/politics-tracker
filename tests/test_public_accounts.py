"""The Public Accounts loaders, on tiny made-up files with the columns of several years."""

from datetime import date
from decimal import Decimal

import pytest

from ingest import public_accounts


@pytest.fixture
def add_table(raw_dir):
    """Save CSV text as one yearly file of a dataset."""

    def add(name, file_name, text, encoding="utf-8-sig"):
        path = raw_dir / "canada_open_data" / f"public_accounts_{name}" / file_name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding=encoding)

    return add


def test_program_with_markup_in_one_year_is_one_program(con, add_table):
    header = "Fscl-yr_Ex-fin,Dept-name_Nom-min_eng,Rcpt-class_Cat-bnfcrs_eng,Rcpt-nm-locn_Nm-lieu-bnfcrs_eng,Aggregate-payments_Versements-totalisant\n"
    act, payee = "the <em>Patent Act</em>", "Beardy's &amp; Okemasis Band"
    add_table("transfer_payments", "2018.csv", f"{header}2017/2018,Health,Payments under {act},{payee},5\n")
    add_table(
        "transfer_payments",
        "2019.csv",
        f"{header}2018/2019,Health,Payments under the Patent Act,Names withheld (12 recipients),7\n",
    )
    public_accounts.load_transfer_payments(con)
    query = "SELECT DISTINCT program, payee FROM core.payments ORDER BY ALL"
    assert con.execute(query).fetchall() == [
        ("Payments under the Patent Act", "Beardy's & Okemasis Band"),
        ("Payments under the Patent Act", None),
    ]
    # The words the publisher printed stay in the raw table.
    query = "SELECT payee FROM raw.federal_transfer_payments WHERE amount = 7"
    assert con.execute(query).fetchone() == ("Names withheld (12 recipients)",)


def test_transfer_payments_across_the_yearly_layouts(con, rows, add_table):
    add_table(
        "transfer_payments",
        "pt-tp-2003-eng.csv",
        "Fscl-yr_Ex-fin,Min-portfolio_Portefeuille-min_eng,Dept-name_Nom-min_eng,Rcpt-class_Cat-bnfcrs_eng,"
        "Rcpt-nm-locn_Nm-lieu-bnfcrs_eng,Aggregate-payments_Versements-totalisant\n"
        '2002/2003,"FARMS","FARMS","Farm grants","Example Farm Guelph Ont",253802\n',
    )
    add_table(
        "transfer_payments",
        "pt-tp-2026.csv",
        "Fscl-yr_Ex-fin,Dept-name_Nom-min_eng,Rcpt-class_Cat-bnfcrs_eng,Rcpt-nm-locn_Nm-lieu-bnfcrs_eng,"
        "Rcpt-nm-locn_Nm-lieu-bnfcrs_fra,City_Ville_eng,Xpnd-current-yr_Dep-ex-courant,"
        "Aggregate-payments_Versements-totalisant\n"
        # The line without a payee is the program's total: the others add up to it.
        '2025/2026,Farms,Farm grants,,,,"1,000,300.25",0\n'
        "2025/2026,Farms,Farm grants,Farmer\u0092s Co-op,La Coop,Guelph,0,700000.25\n"
        "2025/2026,Farms,Farm grants,,Ferme Exemple,Laval,0,200000\n"
        '2025/2026,Farms,Farm grants,"Transfer payments under $100,000 (12 recipients)",,,0,100300\n'
        "2025/2026,Farms,Farm grants,,,,0,-1\n",
    )
    public_accounts.load_transfer_payments(con)
    found = rows(con, "SELECT * FROM core.payments ORDER BY fiscal_year, amount DESC")
    assert [(row["fiscal_year"], row["payee"], row["amount"]) for row in found] == [
        ("2002-03", "Example Farm Guelph Ont", 253802),
        ("2025-26", "Farmer’s Co-op", Decimal("700000.25")),
        ("2025-26", "Ferme Exemple", 200000),
        ("2025-26", "Accounts under $100,000", 100300),
        ("2025-26", None, -1),
    ]
    assert {(row["level"], row["payment_type"], row["program"]) for row in found} == {
        ("federal", "transfer", "Farm grants")
    }
    assert (found[0]["period_start"], found[0]["period_end"]) == (date(2002, 4, 1), date(2003, 3, 31))
    assert con.execute(
        "SELECT payee FROM raw.federal_transfer_payments WHERE is_unnamed_total"
    ).fetchall() == [("Transfer payments under $100,000 (12 recipients)",)]


@pytest.mark.parametrize(
    "line",
    [
        "Service payments under $100,000 (1 payee)",
        "Services payments under $ 100 000 (3 payees)",
        "Payment under $100,000 (1)",
        "Service Payments under $100K (4 payees)",
    ],
)
def test_wordings_of_the_line_for_unnamed_payees(line):
    assert public_accounts.UNNAMED.search(line)


def test_payee_that_only_contains_under_is_not_the_unnamed_line():
    assert not public_accounts.UNNAMED.search("Down Under Payments Ltd")


def objects_file(year, personnel, revenue):
    columns = [f"Std-obj{n}_Art-crnt{n}" for n in range(1, 13)]
    return (
        f"Fscl-yr_Ex-fin,Dept-name_Nom-min_eng,{','.join(columns)},"
        "External-revenues_Revenus-externes,Internal-revenues_Revenus-internes,Amt-units_Mnt-unite\n"
        f"{year},Farms Department,{personnel}{',0' * 9},7,2,{revenue},0,x1000\n"
    )


def test_standard_objects_extend_infobase_backwards(con, rows, add_table):
    add_table("standard_objects", "dmac-meso-2011-eng.csv", objects_file("2010/2011", 50, -3))
    add_table("standard_objects", "dmac-meso-2017-eng.csv", objects_file("2016/2017", 60, 4))
    public_accounts.load_standard_objects(con)
    query = "SELECT category, amount FROM {} WHERE fiscal_year = '{}' ORDER BY amount"
    expected = [
        ("External revenues", -3000),
        ("Other subsidies and payments", 2000),
        ("Public debt charges", 7000),
        ("Personnel", 50000),
    ]
    assert [tuple(r.values()) for r in rows(con, query.format("core.spending", "2010-11"))] == expected
    # InfoBase has the later years, so they stay out of core; revenues are negative in raw
    # whichever way the file prints them.
    assert rows(con, query.format("core.spending", "2016-17")) == []
    assert rows(con, query.format("raw.federal_standard_objects", "2016-17"))[0]["amount"] == -4000


def test_transfers_by_province_takes_the_files_own_year(con, rows, add_table):
    add_table(
        "transfers_by_province",
        "ppt-mtp-2026.csv",
        "Prov-Terr_eng,Adjusts_Rajusts_eng,Type-detail_eng,2025/2026,2024/2025-COMP,Amt-units_Mnt-unite\n"
        "Ontario,,Canada Health Transfer,20,19,x1000000\n"
        ",Accrual and other adjustments,Other,-1,,x1000000\n",
    )
    public_accounts.load_transfers_by_province(con)
    found = rows(con, "SELECT * FROM raw.federal_transfers_by_province ORDER BY amount DESC")
    assert [(r["fiscal_year"], r["province"], r["amount"]) for r in found] == [
        ("2025-26", "Ontario", 20_000_000),
        ("2025-26", None, -1_000_000),
    ]


def test_missing_files_are_skipped(con, raw_dir, capsys):
    for load in public_accounts.LOADERS.values():
        load(con)
    assert capsys.readouterr().out.count("no files, skipped") == 4
