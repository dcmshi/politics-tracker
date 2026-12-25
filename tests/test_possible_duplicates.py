"""Grants and contracts that may be listed twice are marked and said, and stay in every total."""

import pytest

from export.config import DUPLICATE_MIN_VALUE
from ingest.common import connect

LEAST = DUPLICATE_MIN_VALUE


@pytest.fixture
def pages(tmp_path, run_export):
    def build(grants=(), contracts=()):
        con = connect(tmp_path / "test.duckdb")
        for reference, organization, recipient, day, value, description in grants:
            con.execute(
                "INSERT INTO core.grants (level, source, grant_id, organization, recipient, agreement_date, value, description) "
                "VALUES ('federal', 'federal.grants', ?, ?, ?, ?, ?, ?)",
                [reference, organization, recipient, day, value, description],
            )
        # Enough years of contracts for the page to have a complete one.
        con.execute(
            "INSERT INTO core.contracts (level, source, contract_id, organization, vendor, contract_date, value, procurement_method) "
            "SELECT 'federal', 'federal.contracts', 'x' || i, 'Dept', 'V' || i, DATE '2024-04-01' + (i * 30)::INTEGER, 20000, 'competitive' "
            "FROM range(24) t(i)"
        )
        for reference, vendor, day, at_award, value in contracts:
            con.execute(
                "INSERT INTO core.contracts (level, source, contract_id, organization, vendor, contract_date, original_value, value, "
                "procurement_method) VALUES ('federal', 'federal.contracts', ?, 'Dept', ?, ?, ?, ?, 'competitive')",
                [reference, vendor, day, at_award, value],
            )
        con.close()
        return run_export("--only", "contracts")[1]

    return build


def marked(rows, key):
    return {row[key]: row["possible_duplicate_of"] for row in rows}


def test_grants_that_match_are_marked_and_counted(pages):
    day = "2024-05-01"
    found = pages(
        grants=[
            ("g1", "Dept", "City of Ottawa", day, 600e6, None),
            ("g2", "Dept", "CITY OF OTTAWA", day, 600e6, "Light rail"),  # another spelling and text
            # Not the same: the department, the recipient, the day, the amount.
            ("g3", "Other", "City of Ottawa", day, 600e6, None),
            ("g4", "Dept", "City of Oshawa", day, 600e6, None),
            ("g5", "Dept", "City of Ottawa", "2024-05-02", 600e6, None),
            ("g6", "Dept", "City of Ottawa", day, 600e6 + 1, None),
            # Universities share their first words, but are not one recipient.
            ("g7", "Dept", "University of Alberta", day, 8e6, None),
            ("g8", "Dept", "University of Toronto", day, 8e6, None),
            # Nobody knows that these are one recipient.
            ("g9", "Dept", None, day, 7e6, None),
            ("g10", "Dept", None, day, 7e6, None),
        ]
    )
    page = found["contracts"]
    marks = marked(page["grants"]["rows"], "grant_id")
    assert {key: other for key, other in marks.items() if other} == {"g1": "g2", "g2": "g1"}
    assert page["grants_by_year"]["nominal"][0]["points"][0][1] == 6 * 600e6 + 1 + 2 * 8e6 + 2 * 7e6
    for block in ("grants_by_year", "grants_by_organization", "top_recipients", "grants"):
        caveat = page[block]["sources"][0]["caveat"]
        assert "1 agreement of $1 million or more, worth $600 million" in caveat
    (group,) = found["contracts/possible_duplicates"]["rows"]
    assert (group["records"], group["repeated"], group["references"]) == (2, 600_000_000, "g1; g2")
    assert page["record_lists"] == {"possible_duplicates": 1}


@pytest.mark.parametrize(("value", "groups"), [(LEAST, 1), (LEAST - 1, 0)])
def test_only_large_amounts_are_enough_by_themselves(pages, value, groups):
    rows = [(name, "Dept", "A school", "2024-05-01", value, f"Text {name}") for name in ("g1", "g2")]
    found = pages(grants=rows)
    assert len(found.get("contracts/possible_duplicates", {}).get("rows", [])) == groups


def test_small_grants_that_repeat_in_everything_are_said_too(pages):
    rows = [(name, "Dept", "A school", "2024-05-01", 50_000, "Books") for name in ("g1", "g2", "g3")]
    page = pages(grants=rows)["contracts"]
    assert (
        "2 smaller agreements, worth $100,000, repeating another in every detail"
        in page["grants"]["sources"][0]["caveat"]
    )
    assert not any(row["possible_duplicate_of"] for row in page["grants"]["rows"])


def test_contracts_match_by_their_value_at_award(pages):
    found = pages(
        contracts=[
            # One contract under two numbers, of which one was amended later.
            ("c1", "Canadian Bank Note Company Ltd", "2024-05-24", 230e6, 269e6),
            ("c2", "CANADIAN BANK NOTE CO", "2024-05-24", 230e6, 272e6),
            # The same value now is not enough.
            ("c3", "Canadian Bank Note", "2024-05-24", 100e6, 272e6),
            # Without a value at award, the value now stands for it.
            ("c4", "Paving Inc.", "2024-06-01", None, 12e6),
            ("c5", "Paving", "2024-06-01", None, 12e6),
        ]
    )
    page = found["contracts"]
    marks = marked(page["contracts"]["rows"], "contract_id")
    assert {key: other for key, other in marks.items() if other} == {
        "c1": "c2",
        "c2": "c1",
        "c4": "c5",
        "c5": "c4",
    }
    rows = found["contracts/possible_duplicates"]["rows"]
    assert [(row["agreed"], row["repeated"]) for row in rows] == [
        (230_000_000, 269_000_000),
        (12_000_000, 12_000_000),
    ]
    caveat = page["contracts"]["sources"][0]["caveat"]
    assert "2 contracts, worth $281 million" in caveat
