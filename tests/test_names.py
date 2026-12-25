"""Names that name nobody are "not stated" everywhere: in core, in rankings, in shares and in lists of payees."""

import pytest

from ingest.common import connect
from ingest.names import stated_name, without_markup

CONTRACTS = "INSERT INTO core.contracts (level, source, contract_id, organization, vendor, contract_date, value, procurement_method) "
GRANTS = "INSERT INTO core.grants (level, source, grant_id, organization, program, recipient, agreement_date, value) "


@pytest.mark.parametrize(
    "published",
    [
        "REDACTED",
        "Redacted/Caviardé",
        "[REDACTED]",
        "Name Redacted",
        "Nom caviardé",
        "Withheld / Retenu",
        "Information withheld",
        "Protected",
        "Confidential",
        "Names withheld (71,331 recipients)",
        "NULL",
        "n/a",
        "Local Supplier",
        "INDIVIDUAL X",
        None,
    ],
)
def test_words_in_place_of_a_name_become_null(con, published):
    assert con.execute(
        f"SELECT {stated_name('name')} FROM (SELECT ?::VARCHAR AS name)", [published]
    ).fetchone() == (None,)


@pytest.mark.parametrize(
    "published",
    [
        "Shoppers Confidential",
        "Media Classified Corporation",
        "Les Éditions Protégez-Vous",
        "Secretariat of the Haida Nation",
        "Multiple Sclerosis Society of Canada",
        "9046-6095",  # a numbered company, with nothing left once the digits are gone
        "株式会社",
    ],
)
def test_a_name_with_such_a_word_in_it_is_kept_as_published(con, published):
    assert con.execute(f"SELECT {stated_name('name')} FROM (SELECT ? AS name)", [published]).fetchone() == (
        published,
    )


@pytest.mark.parametrize(
    ("published", "plain"),
    [
        ("s 103 of the <em>Patent Act</em>", "s 103 of the Patent Act"),
        ("the <MI>Sechelt Band<D> <MI>Act<D>", "the Sechelt Band Act"),
        ("Beardy's & amp; Okemasis", "Beardy's & Okemasis"),
        ("Med &Amp; Home", "Med & Home"),
        ("N&#299;ewe", "Nīewe"),
        ("Johnson &Sons; a < b > c", "Johnson &Sons; a < b > c"),
    ],
)
def test_markup_left_in_a_name_is_taken_out(published, plain):
    assert without_markup(published) == plain


@pytest.fixture
def pages(tmp_path, run_export):
    """An organization with 30 contracts: ten of a redacted vendor, the largest, and twenty of others."""
    con = connect(tmp_path / "test.duckdb")
    con.execute(
        CONTRACTS + "SELECT 'federal', 'federal.contracts', i::VARCHAR, 'Dept', "
        "CASE WHEN i < 10 THEN NULL WHEN i < 20 THEN 'Large Ltd.' ELSE 'Firm ' || i END, "
        "DATE '2024-04-01' + (i * 12)::INTEGER, CASE WHEN i < 10 THEN 5e6 WHEN i < 20 THEN 3e6 ELSE 1e6 END, 'competitive' "
        "FROM range(30) t(i)"
    )
    # Contracts of the next year, so that this one is known to be complete.
    con.execute(
        CONTRACTS + "SELECT 'federal', 'federal.contracts', 'x' || i, 'Dept', 'Later', "
        "DATE '2025-04-01' + (i * 30)::INTEGER, 20000, 'competitive' FROM range(12) t(i)"
    )
    con.execute(
        GRANTS + "VALUES ('federal', 'federal.grants', 'g1', 'Dept', 'Fund', NULL, DATE '2024-05-01', 9e6), "
        "('federal', 'federal.grants', 'g2', 'Dept', 'Fund', 'A school', DATE '2024-05-01', 2e6)"
    )
    con.execute(
        "INSERT INTO core.load_log (source, core_table, row_count) VALUES ('federal.contracts', 'core.contracts', 42)"
    )
    con.close()
    return run_export("--only", "contracts,about")[1]


def test_a_vendor_not_stated_is_in_totals_but_in_no_ranking(pages):
    contracts = pages["contracts"]
    vendors = contracts["top_vendors"]
    assert vendors["rows"][0]["label"] == "Large Ltd."
    assert vendors["apart"] == {
        "label": "Vendor not stated",
        "value": 50_000_000,
        "level": None,
        "note": "10 contracts",
    }
    assert contracts["top_recipients"]["apart"]["value"] == 9_000_000
    row = contracts["organizations"]["rows"][0]
    assert (row["value"], row["top_vendor"]) == (90_000_000, "Large Ltd.")
    # Of the $40 million whose vendor is known, not of the $90 million.
    assert row["top3_vendor_share"] == round(32 / 40, 4)
    caveat = next(row["caveat"] for row in pages["about"]["sources"] if row["source"] == "federal.contracts")
    assert "10 contracts, worth $50 million, without a vendor's name" in caveat


def test_a_payee_not_stated_is_an_amount_of_its_own(tmp_path):
    from export.common import Database

    con = connect(tmp_path / "test.duckdb")
    con.execute(
        "CREATE TABLE core.organization_names AS SELECT 'federal' AS level, 'Dept' AS published_name, '1' AS organization_id"
    )
    con.execute(
        "INSERT INTO core.payments (level, source, period_start, organization, program, payee, amount) VALUES "
        "('federal', 's', DATE '2024-04-01', 'Dept', 'P', NULL, 70), ('federal', 's', DATE '2024-04-01', 'Dept', 'P', NULL, 5), "
        "('federal', 's', DATE '2024-04-01', 'Dept', 'P', 'A', 20), ('federal', 's', DATE '2024-04-01', 'Dept', 'P', 'Accounts under $100,000', 5)"
    )
    con.close()
    (row,) = Database(tmp_path / "test.duckdb").rows("explore_payees", {"source": "s", "shown": 10})
    assert (row["amount"], row["withheld"], row["unnamed"], row["payee_count"]) == (100, 75, 5, 1)
    assert [name for name, _ in row["payees"]] == ["A"]
