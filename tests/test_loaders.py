"""A few loaders, run on tiny made-up files laid out like the published ones."""

from datetime import date
from decimal import Decimal

import pytest

from ingest import federal, ontario, parliament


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
    "load", [federal.load_contracts, parliament.load_votes, ontario.load_public_salaries]
)
def test_loader_without_files_says_so_and_writes_nothing(con, raw_dir, capsys, load):
    load(con)
    assert "skipped" in capsys.readouterr().out
    assert con.execute("SELECT count(*) FROM core.load_log").fetchone() == (0,)
