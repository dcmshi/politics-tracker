"""Bugs found by auditing the figures, and the rules that keep them from coming back."""

import csv
import json
import sys
from datetime import date, datetime

import duckdb
import pytest

import export.__main__ as exporter
import ingest.__main__ as runner
from ingest import common, federal, ontario, sectors, toronto


@pytest.fixture
def write_raw(raw_dir):
    """Write a small CSV where a spider would have saved it. Missing columns stay empty."""

    def write(folder, name, columns, rows):
        path = raw_dir / folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, columns)
            writer.writeheader()
            writer.writerows(rows)

    return write


# --- Database -------------------------------------------------------------------


def payments(amounts):
    return f"SELECT 'ontario' AS level, 'Payee' AS payee, unnest({amounts}) AS amount"


def test_sums_of_money_do_not_depend_on_the_order_of_rows(con):
    amounts = [1e13, 0.01, -1e13, 0.02]
    for source, order in (("a", amounts), ("b", amounts[::-1])):
        common.replace_source(con, "core.payments", source, payments(order))
    sums = con.execute("SELECT sum(amount) FROM core.payments GROUP BY source").fetchall()
    assert [float(total) for (total,) in sums] == [0.03, 0.03]


def test_rows_are_stored_sorted(con):
    common.replace_source(con, "core.payments", "a", payments([3, 1, 2]))
    assert [float(n) for (n,) in con.execute("SELECT amount FROM core.payments").fetchall()] == [1, 2, 3]


def test_older_database_gets_exact_money_columns(tmp_path):
    path = tmp_path / "old.duckdb"
    with duckdb.connect(str(path)) as old:
        old.execute("CREATE SCHEMA core")
        old.execute("CREATE TABLE core.payments (level VARCHAR, source VARCHAR, amount DOUBLE)")
        old.execute("INSERT INTO core.payments VALUES ('ontario', 'a', 0.1), ('ontario', 'a', 0.2)")
    con = common.connect(path)
    assert con.execute(
        "SELECT typeof(any_value(amount)), sum(amount) = 0.3 FROM core.payments"
    ).fetchone() == (
        "DECIMAL(18,2)",
        True,
    )
    con.close()


@pytest.mark.parametrize(
    ("column", "value"), [("grain", "annual"), ("measure", "spent"), ("level", "quebec")]
)
def test_spending_rejects_unknown_words(con, column, value):
    row = {"level": "federal", "grain": "year", "measure": "actual"} | {column: value}
    query = "SELECT DATE '2024-04-01' AS period_start, DATE '2025-03-31' AS period_end, " + ", ".join(
        f"'{word}' AS {name}" for name, word in row.items()
    )
    with pytest.raises(duckdb.ConstraintException):
        common.replace_source(con, "core.spending", "a", query)


def test_load_state_records_the_newest_run(con, raw_dir, tmp_path):
    code = tmp_path / "loader.py"
    code.touch()
    runner.run_loader(con, "x", lambda con: None, code)
    con.execute("UPDATE core.load_state SET loaded_at = TIMESTAMP '2020-01-01'")
    runner.run_loader(con, "x", lambda con: None, code)
    assert con.execute("SELECT loaded_at FROM core.load_state").fetchone()[0] > datetime(2021, 1, 1)


def test_loader_that_failed_part_way_runs_again(con, raw_dir, tmp_path):
    code = tmp_path / "loader.py"
    code.touch()

    def load(con):
        common.raw_files("spider", "folder")

    def fail(con):
        load(con)
        raise ValueError("after replacing one of its tables")

    runner.run_loader(con, "x", load, code)
    assert runner.is_current(con, "x", code)
    with pytest.raises(ValueError, match="one of its tables"):
        runner.run_loader(con, "x", fail, code)  # as with --force, on unchanged files
    assert not runner.is_current(con, "x", code)


def test_loader_runs_again_when_a_file_was_saved_while_it_ran(con, raw_dir, tmp_path, capsys):
    code, folder = tmp_path / "loader.py", raw_dir / "spider" / "folder"
    code.touch()
    folder.mkdir(parents=True)
    runner.run_loader(con, "x", lambda con: common.raw_files("spider", "folder"), code)

    def load(con):
        common.raw_files("spider", "folder")
        (folder / "new.csv").write_text("a")  # by a spider, after the loader listed its files

    runner.run_loader(con, "x", load, code)
    assert not runner.is_current(con, "x", code)
    assert "will run again next time" in capsys.readouterr().out


def test_loader_runs_again_when_a_module_it_takes_helpers_from_changes(con, raw_dir, tmp_path):
    (tmp_path / "loader.py").write_text("from ingest.helpers import a\nfrom ingest.common import raw_files\n")
    (tmp_path / "helpers.py").write_text("from ingest.deeper import b\n")
    (tmp_path / "deeper.py").write_text("from ingest.loader import c\n")  # a circle ends too
    code = tmp_path / "loader.py"
    runner.run_loader(con, "x", lambda con: common.raw_files("spider", "folder"), code)
    assert runner.is_current(con, "x", code)
    (tmp_path / "deeper.py").write_text("b = 2\n")
    assert not runner.is_current(con, "x", code)


def test_unknown_loader_is_rejected(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["ingest", "--only", "federal.contracts,federal.contract"])
    with pytest.raises(SystemExit) as stopped:
        runner.main()
    assert stopped.value.code == 2
    assert "unknown loader: federal.contract\n" in capsys.readouterr().err


def test_compact_shrinks_the_file_and_keeps_the_rows(tmp_path):
    path = tmp_path / "db.duckdb"
    con = common.connect(path)
    for _ in range(4):  # each run leaves the space of the one before
        common.replace_source(
            con,
            "core.payments",
            "a",
            "SELECT 'ontario' AS level, md5(range::VARCHAR) AS payee, range AS amount FROM range(100000)",
        )
        con.execute("CHECKPOINT")
    con.close()
    before, after = common.compact(path)
    assert after < before
    assert common.compact(path) == (after, after)  # nothing left to reclaim, so it is not copied again
    con = common.connect(path)
    assert con.execute("SELECT count(*), sum(amount) = 4999950000 FROM core.payments").fetchone() == (
        100000,
        True,
    )
    assert con.execute("SELECT count(*) FROM core.load_log").fetchone() == (4,)
    con.close()


# --- Federal grants and contracts --------------------------------------------------

GRANT_COLUMNS = [
    "ref_number",
    "amendment_number",
    "amendment_date",
    "agreement_type",
    "recipient_type",
    "recipient_business_number",
    "recipient_legal_name",
    "recipient_operating_name",
    "recipient_country",
    "recipient_province",
    "recipient_city",
    "recipient_postal_code",
    "federal_riding_name_en",
    "federal_riding_number",
    "prog_name_en",
    "prog_name_fr",
    "agreement_title_en",
    "agreement_number",
    "agreement_value",
    "agreement_start_date",
    "agreement_end_date",
    "description_en",
    "owner_org",
    "owner_org_title",
]


@pytest.fixture
def load_grants(con, write_raw):
    """Load grants given as (reference, number, amendment, start, end, value); returns {id: value}."""

    def load(*grants, department="nrc-cnrc"):
        names = (
            "ref_number",
            "agreement_number",
            "amendment_number",
            "agreement_start_date",
            "agreement_end_date",
            "agreement_value",
        )
        same = {"recipient_legal_name": "Example Laboratory", "owner_org": department}
        # A seventh value is the recipient, an eighth the department.
        names = (*names, "recipient_legal_name", "owner_org")
        rows = [same | dict(zip(names, grant, strict=False)) for grant in grants]
        write_raw("canada_open_data/grants", "grants.csv", GRANT_COLUMNS, rows)
        federal.load_grants(con)
        return {
            key: float(value)
            for key, value in con.execute(
                "SELECT grant_id, value FROM core.grants ORDER BY grant_id"
            ).fetchall()
        }

    return load


@pytest.mark.parametrize("number", ["N/A", "n/a", "None\tNone", "Batch", "-", "0"])
def test_grants_without_an_agreement_number_stay_separate(load_grants, number):
    grants = load_grants(
        ("R-1", number, 0, "2019-01-01", "2019-03-31", 47),
        ("R-2", number, 0, "2019-01-01", "2019-03-31", 3),
    )
    assert grants == {"nrc-cnrc:R-1": 47, "nrc-cnrc:R-2": 3}


def test_agreement_renewed_under_the_same_number_is_a_new_grant(load_grants):
    grants = load_grants(
        ("R-1", "A1-65", 0, "2015-04-01", "2020-03-31", 270),
        ("R-2", "A1-65", 1, "2015-04-01", "2020-09-30", 300),
        ("R-3", "A1-65", 0, "2020-09-30", "2025-03-31", 268),
        ("R-4", "A1-65", 0, "2025-04-01", "2030-03-31", 399),
    )
    assert grants == {
        "nrc-cnrc:A1-65:exampl": 300,
        "nrc-cnrc:A1-65:exampl:2": 268,
        "nrc-cnrc:A1-65:exampl:3": 399,
    }


def test_grant_reported_again_without_an_amendment_number_is_one_grant(load_grants):
    # Immigration files each new total as amendment 0 with a later start and no end date.
    grants = load_grants(
        ("R-1", "S14", 0, "2014-03-13", "", 24),
        ("R-2", "S14", 0, "2015-03-09", "", 25),
        ("R-3", "S14", 0, "2015-03-09", "", 25),
    )
    assert grants == {"nrc-cnrc:S14:exampl": 25}


def test_addition_reported_by_both_halves_of_a_split_department_counts_once(load_grants):
    claim = ("1819-HQ-1", 0, "2019-03-01", "2019-03-31", 239)
    yearly = ("1617-BC-3", 0, "2016-04-01", "2026-03-31", 45)
    grants = load_grants(
        ("910A-2018-2019-Qrt4-0003602", *claim),
        ("1910-2018-2019-Qrt4-0006896", *claim),
        # The same amount again in another year, or twice from one office, is new money.
        ("1910-2021-2022-Qrt4-0010497", *yearly),
        ("1910-2022-2023-Qrt4-0025185", *yearly),
        ("1910-2022-2023-Qrt4-0025186", *yearly),
        department="aandc-aadnc",
    )
    assert grants == {"aandc-aadnc:1617-BC-3": 135, "aandc-aadnc:1819-HQ-1": 239}


def test_grant_with_a_reworded_number_or_recipient_counts_once(load_grants):
    may = ("2020-05-25", "2021-03-31")
    grants = load_grants(
        # The number was typed again another way, in the same report or under a new reference.
        ("R-1", "2021 Canada-Alberta", 0, *may, 204),
        ("R-1", "2021 Canada-Alberta Feed", 1, *may, 205),
        ("R-2", "000015688", 0, *may, 55),
        ("R-3", "15688", 1, *may, 56),
        # The recipient changed its name, or is written in another language.
        ("R-4", "514281", 2, *may, 139, "Ryerson University"),
        ("R-4", "514281", 3, "2022-01-01", "", 64, "Toronto Metropolitan University"),
        ("R-5", "", 0, *may, 150, "Government of Quebec"),
        ("R-5", "162735", 1, *may, 151, "Quebec Government"),
        ("R-6", "7062701 D1", 0, *may, 125, "CFGB - Foodgrains Bank"),
        ("R-6", "5007062701 P1", 1, *may, 126, "Foodgrains Bank"),
    )
    assert sorted(grants.values()) == [56, 64, 126, 151, 205]


def test_reference_used_again_for_another_agreement_stays_separate(load_grants):
    grants = load_grants(
        ("R-1", "BC-2167", 0, "2016-11-10", "2019-03-31", 2, "Sun Country Farm"),
        ("R-1", "ACS-OF-79", 1, "2022-02-07", "2024-09-27", 49, "Soil Association"),
        ("R-3", "CASPP-068", 0, "2021-04-01", "2023-03-31", 1925, "Canadian Food Network"),
        ("R-3", "CASPP-058", 1, "2020-11-17", "2023-03-31", 577, "Canadian Centre for Pigs"),
        # The same day, but another recipient, number and amount.
        ("R-2", "COVID19-02", 0, "2020-05-25", "2021-03-31", 1, "Aviation Council"),
        ("R-2", "COVID19-07", 1, "2020-05-25", "2021-03-31", 171, "A University"),
    )
    assert sorted(grants.values()) == [1, 2, 49, 171, 577, 1925]


def test_amendment_filed_under_another_recipients_number_stays_separate(load_grants):
    grants = load_grants(
        # One reference and one number, but nothing else in common.
        ("141-Q4-04000", "18155325", 0, "2022-12-26", "2024-03-31", 147, "Musqueam Indian Band"),
        ("141-Q4-04000", "18155325", 1, "2020-04-01", "2024-04-30", 15002, "The Immigrant Services Society"),
        ("141-Q4-04000", "18155325", 2, "2022-12-26", "2024-03-31", 223, "Musqueam Indian Band"),
        # A word in common, or the same start or value, is enough to be a new name of one recipient.
        ("R-2", "161186", 0, "2014-04-01", "2019-06-30", 37, "Tshiuetin Rail Transportation"),
        ("R-2", "161186", 1, "2014-09-18", "2021-06-30", 52, "Transport Ferroviaire Tshiuetin"),
        ("R-3", "508613", 0, "2010-06-18", "2012-12-31", 1967, "Example Laboratory"),
        ("R-3", "508613", 1, "2011-02-22", "2032-04-30", 1967, "Firan Group"),
    )
    assert sorted(grants.values()) == [52, 223, 1967, 15002]


# (department, recipient, program in English, in French, title, description) -> (program, where it was read).
FUND = "Integrated Fisheries Initiative (IFI)"
BATCH = "batch report│rapport en lots"
PROGRAMS = {
    # The department's own field, in either language, stands as it is.
    ("dfo-mpo", "A band", FUND, "", "", "Boats for a harbour"): (FUND, None),
    ("dfo-mpo", "A band", "", "Fonds│Fund", "", "Boats for a harbour"): ("Fonds", None),
    # The description is a name the department uses, whatever its case, accents and opening words.
    ("dfo-mpo", "A band", "", "", "New boats", "integrated  FISHERIES initiative"): (FUND, "description"),
    ("dfo-mpo", "A band", "", "", "", f"Contributions under the {FUND}"): (FUND, "description"),
    ("dfo-mpo", "A band", "N/A", "", "Contribution to the Fonds", ""): ("Fonds", "description"),
    # What only mentions a program, or is another department's, names none; nor does what a project is about.
    ("dfo-mpo", "A band", "", "", "", f"A study that builds on the {FUND}"): (None, None),
    ("pch", "A band", "", "", "", FUND): (None, None),
    ("pch", "A band", "", "", "Summer Festival Program", "Celebrating summer."): (None, None),
    ("pch", "A band", "", "A note on the grant. See file 12.", "", ""): (None, None),
    # A batch report adds up what one program paid, so a short description is that program.
    ("vac-acc", BATCH, "", "", "", " Disability  Pensions"): ("Disability Pensions", "description"),
    ("vac-acc", BATCH, "", "", "Paid Leave", "These grants help students. They are paid once."): (
        "Paid Leave",
        "description",
    ),
    ("vac-acc", BATCH, "", "", "", "Batch"): (None, None),
    ("vac-acc", BATCH, "", "", "", " ".join(["word"] * 13)): (None, None),
    ("vac-acc", "A legion", "", "", "", "Repairs to a hall"): (None, None),
}


def test_a_blank_program_is_read_from_the_description_only_if_it_names_one(con, write_raw):
    columns = ("owner_org", "recipient_legal_name", "prog_name_en", "prog_name_fr", "agreement_title_en")
    rows = [
        dict(zip((*columns, "description_en"), published, strict=True))
        | {"ref_number": f"001-2024-2025-Q4-{number:02}", "amendment_number": 0, "agreement_value": 10}
        for number, published in enumerate(PROGRAMS)
    ]
    write_raw("canada_open_data/grants", "grants.csv", GRANT_COLUMNS, rows)
    federal.load_grants(con)
    found = con.execute("SELECT program, program_from FROM core.grants ORDER BY grant_id[-2:]").fetchall()
    assert dict(zip(PROGRAMS, found, strict=True)) == PROGRAMS
    # The raw table says the same of each report, beside the field as published.
    assert con.execute(
        "SELECT count(*) FROM raw.federal_grants WHERE program_from = 'description' AND prog_name_en IS NULL"
    ).fetchone() == (4,)


def test_the_program_of_an_agreement_with_many_says_where_the_largest_was_read(con, write_raw):
    same = {
        "owner_org": "isc-sac",
        "recipient_legal_name": "A band",
        "agreement_number": "2425-ON-1",
        "agreement_start_date": "2024-04-01",
        "amendment_number": 0,
    }
    rows = [
        same | {"ref_number": "1910-2024-2025-Qrt1-1", "agreement_value": 10, "prog_name_en": "Schools"},
        same | {"ref_number": "1910-2024-2025-Qrt2-2", "agreement_value": 5, "description_en": "SCHOOLS"},
        same | {"ref_number": "1910-2024-2025-Qrt3-3", "agreement_value": 90},
    ]
    write_raw("canada_open_data/grants", "grants.csv", GRANT_COLUMNS, rows)
    federal.load_grants(con)
    assert con.execute("SELECT program, program_from, value FROM core.grants").fetchall() == [
        ("Schools", None, 105)
    ]


def test_research_council_reference_used_again_is_a_new_award(load_grants):
    grants = load_grants(
        ("110_2023_2024_Q4_360", "110_2023_2024_Q4_360", 0, "2024-03-15", "2028-03-14", 1195000),
        ("110_2023_2024_Q4_360", "110_2023_2024_Q4_360", 1, "2023-09-01", "2023-12-31", 6000),
        department="nserc-crsng",
    )
    assert sorted(grants.values()) == [6000, 1195000]


def test_agreement_reported_by_two_departments_counts_once(load_grants):
    claim = ("1819-HQ-430", 0, "2018-11-06", "2019-03-31", 145, "Example Nation")
    grants = load_grants(
        ("910A-2019-2020-Qrt1-0001072", *claim, "isc-sac"),
        ("0420-2019-2020-Qrt1-0000030", *claim, "aandc-aadnc"),
        # Each has money of its own under one number.
        ("910A-2019-2020-Qrt1-0001073", "1819-HQ-9", *claim[1:4], 7, "Example Nation", "isc-sac"),
        ("0420-2019-2020-Qrt1-0000031", "1819-HQ-9", *claim[1:4], 5, "Example Nation", "aandc-aadnc"),
    )
    assert grants == {"aandc-aadnc:1819-HQ-430": 145, "aandc-aadnc:1819-HQ-9": 5, "isc-sac:1819-HQ-9": 7}


def test_contract_whose_number_is_typed_in_two_ways_counts_once(con, add_raw):
    path = add_raw("contracts.csv", "canada_open_data", "contracts", "contracts.csv")
    with path.open(encoding="utf-8-sig", newline="") as handle:
        award, *_ = [row for row in csv.DictReader(handle) if row["original_value"]]
    award |= {
        "instrument_type": "C",
        "reporting_period": "2023-2024-Q1",
        "reference_number": "C-2023-2024-Q1-1",
    }
    amendment = award | {
        "instrument_type": "A",
        "reporting_period": "2023-2024-Q2",
        "reference_number": "C-2023-2024-Q2-1",
        "contract_value": "900000",
    }
    award["procurement_id"], amendment["procurement_id"] = "W8485-04-QH10", "w8485-04QH10"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, list(award))
        writer.writeheader()
        writer.writerows([award, amendment])
    federal.load_contracts(con)
    assert con.execute("SELECT value FROM core.contracts").fetchall() == [(900000,)]


def test_award_facts_come_from_the_award_when_an_amendment_is_in_the_same_quarter(con, add_raw):
    path = add_raw("contracts.csv", "canada_open_data", "contracts", "contracts.csv")
    with path.open(encoding="utf-8-sig", newline="") as handle:
        award, *_ = [row for row in csv.DictReader(handle) if row["original_value"]]
    award |= {
        "instrument_type": "C",
        "solicitation_procedure": "TC",
        "reference_number": "C-2023-2024-Q1-00002",
    }
    # The amendment has the lower number and a mistyped original value.
    amendment = award | {
        "instrument_type": "A",
        "solicitation_procedure": "TN",
        "reference_number": "C-2023-2024-Q1-00001",
        "original_value": "99999999",
    }
    award["reporting_period"] = amendment["reporting_period"] = "2023-2024-Q1"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, list(award))
        writer.writeheader()
        writer.writerows([amendment, award])
    federal.load_contracts(con)
    method, original = con.execute("SELECT procurement_method, original_value FROM core.contracts").fetchone()
    assert (method, float(original)) == ("competitive", float(award["original_value"]))


# --- Toronto and Ontario ------------------------------------------------------------

AWARD_COLUMNS = [
    "_id",
    "Document Number",
    "Division",
    "Solicitation Document Description",
    "RFx (Solicitation) Type",
    "High Level Category",
    "Award",
]


def test_toronto_award_listed_with_and_without_an_ampersand_counts_once(con, write_raw):
    winners = [
        {"Successful_Bidder": vendor, "Date_Awarded": day, "Award_Amount": "24721984.93"}
        for vendor, day in (("D CRUPI & SONS LIMITED", "2024-06-24"), ("D CRUPI AND SONS", "2024-06-26"))
    ]
    row = {
        "_id": 1,
        "Document Number": "4495674420",
        "Division": "City Clerks Office",
        "RFx (Solicitation) Type": "RFT",
        "Award": json.dumps(winners),
    }
    write_raw("toronto_open_data/bids_awarded_contracts", "awards.csv", AWARD_COLUMNS, [row])
    toronto.load_awarded_contracts(con)
    assert con.execute("SELECT vendor, contract_date, organization FROM core.contracts").fetchall() == [
        ("D CRUPI & SONS LIMITED", date(2024, 6, 24), "City Clerk's Office")
    ]


@pytest.mark.parametrize(
    ("published", "usual"),
    [
        ("Children?s Services", "Children's Services"),
        ("Childrens Services", "Children's Services"),
        ("City Manager's Office", "City Manager's Office"),
        ("City Manager Services", "City Manager Services"),
        ("Information and Technology", "Information & Technology"),
        ("Seniors Services & Long Term Care", "Seniors Services & Long-Term Care"),
    ],
)
def test_division_name(con, published, usual):
    assert con.execute(
        f"SELECT {toronto.division_name('x')} FROM (SELECT ? AS x)", [published]
    ).fetchone() == (usual,)


def test_salary_list_is_stored_once(con, add_raw):
    add_raw("sunshine-2023.csv", "ontario_sunshine", "2023", "tbs-pssd-compendium-2023-en-2024-03-28.csv")
    ontario.load_public_salaries(con)
    tables = {name for (name,) in con.execute("SELECT table_name FROM duckdb_tables()").fetchall()}
    assert "public_salaries" in tables
    assert not {"ontario_public_salaries", "salary_list"} & tables


@pytest.mark.parametrize(
    ("level", "organization", "program", "sector"),
    [
        (
            "ontario",
            "Ministry Of Citizenship, Immigration And International Trade",
            None,
            "Social services and housing",
        ),
        ("ontario", "International Trade", None, "Economy and jobs"),
        ("ontario", "Finance", "Treasury Program", "Debt charges"),
        ("ontario", "Finance", "Ministry Administration Program", "General government"),
        ("federal", "VIA HFR - VIA TGF Inc.", None, "Transportation and infrastructure"),
    ],
)
def test_sector_of(con, level, organization, program, sector):
    con.execute(
        "INSERT INTO core.spending (level, source, period_start, period_end, grain, organization, program, measure)"
        " VALUES (?, 'test', '2024-04-01', '2025-03-31', 'year', ?, ?, 'actual')",
        [level, organization, program],
    )
    sectors.apply(con)
    assert con.execute("SELECT sector FROM core.spending").fetchone() == (sector,)


# --- Export ---------------------------------------------------------------------------


@pytest.fixture
def export_pages(tmp_path, monkeypatch):
    """Load the given (table, source, select) in order into a new database and export some pages."""

    def run(only, loads, name="db"):
        con = common.connect(tmp_path / f"{name}.duckdb")
        for table, source, query in loads:
            common.replace_source(con, table, source, query)
        # The page's time stamp is the load time, which is not what is compared here.
        con.execute("UPDATE core.load_log SET loaded_at = TIMESTAMP '2026-01-01'")
        con.close()
        out = tmp_path / name
        arguments = ["--db", str(tmp_path / f"{name}.duckdb"), "--out", str(out), "--only", only]
        monkeypatch.setattr(sys, "argv", ["export", *arguments])
        assert exporter.main() == 0
        return {path.stem: path.read_bytes() for path in (out / "data").glob("*.json")}

    return run


def test_export_does_not_depend_on_load_order(export_pages):
    def contracts(source, level, vendors):
        listed = ", ".join(f"('{vendor}', {value})" for vendor, value in vendors)
        return (
            "core.contracts",
            source,
            f"""SELECT '{level}' AS level, 'C-' || range AS contract_id, 'Transport' AS organization, vendor,
                       DATE '2024-05-01' + (range * 30)::INTEGER AS contract_date, value,
                       'competitive' AS procurement_method
                FROM range(24), (VALUES {listed}) AS v(vendor, value)""",
        )

    def grants(source, recipients):
        listed = ", ".join(f"('{recipient}')" for recipient in recipients)
        return (
            "core.grants",
            source,
            f"""SELECT 'toronto' AS level, recipient, DATE '2024-01-01' AS agreement_date, 5000 AS value
                FROM (VALUES {listed}) AS v(recipient)""",
        )

    # Spellings of one vendor used equally often, amounts that do not add up exactly in
    # binary, and grants of equal value without an id.
    loads = [
        contracts("federal.contracts", "federal", [("Acme Inc.", 0.1), ("ACME INC", 1e13), ("Acme", 0.2)]),
        contracts("toronto.awarded_contracts", "toronto", [("Bolt Ltd", 0.3), ("BOLT LTD.", 1e12)]),
        grants("toronto.community_grants", ["B", "A"]),
        grants("federal.grants", ["D", "C"]),
    ]
    first = export_pages("contracts,flags", loads, "first")
    second = export_pages("contracts,flags", loads[::-1], "second")
    assert set(first) == {"contracts", "flags", "index"}
    assert first == second


def test_supplier_spellings_are_added_together(export_pages):
    query = """SELECT 'ontario' AS level, '2025-26' AS fiscal_year, DATE '2025-04-01' AS period_start,
                      DATE '2026-03-31' AS period_end, 'Health' AS organization, 'vendor' AS payment_type, payee, amount
               FROM (VALUES ('Flextrack Inc.', 290), ('Flextrack Inc', 75), ('Paving Ltd', 300)) AS v(payee, amount)"""
    pages = export_pages("ontario", [("core.payments", "ontario.payments", query)])
    rows = json.loads(pages["ontario"])["top_suppliers"]["rows"]
    assert [(row["label"], row["value"]) for row in rows] == [("Flextrack Inc.", 365), ("Paving Ltd", 300)]


def test_mp_whose_printed_name_changed_keeps_all_quarters(export_pages):
    query = """SELECT 'federal' AS level, 'mp' AS role, person_name, 'staff_salaries' AS category, amount,
                      period_start, (period_start + INTERVAL 3 MONTH - INTERVAL 1 DAY)::DATE AS period_end
               FROM (VALUES ('van Koeverden, Adam', DATE '2025-04-01', 20000),
                            ('van Koeverden, Hon. Adam', DATE '2025-07-01', 30000),
                            ('Van Koeverden, Hon. Adam', DATE '2025-10-01', 40000),
                            ('Van Koeverden, Hon. Adam', DATE '2026-01-01', 50000)) AS v(person_name, period_start, amount)"""
    pages = export_pages("politicians", [("core.expenses", "parliament.commons_expenses", query)])
    rows = json.loads(pages["politicians"])["people"]["rows"]
    assert [(row["name"], row["total_expenses"]) for row in rows] == [("Adam Van Koeverden", 140000)]
