"""Names that name nobody: which of four kinds each is, and that the site says so in rankings, shares, lists and cautions."""

import pytest

from export.config import NAME_KINDS
from ingest.common import connect
from ingest.names import NOT_STATED, name_kind, stated_name, without_markup

CONTRACTS = "INSERT INTO core.contracts (level, source, contract_id, organization, vendor, contract_date, value, procurement_method) "
GRANTS = "INSERT INTO core.grants (level, source, grant_id, organization, program, recipient, agreement_date, value) "


def read(con, published):
    """(name, kind) as a loader stores them."""
    return con.execute(
        f"SELECT {stated_name('name')}, {name_kind('name')} FROM (SELECT ?::VARCHAR AS name)", [published]
    ).fetchone()


@pytest.mark.parametrize(
    ("published", "kind"),
    [
        ("REDACTED", "withheld"),
        ("Redacted/Caviardé", "withheld"),
        ("[REDACTED]", "withheld"),
        ("Name Redacted", "withheld"),
        ("Nom caviardé", "withheld"),
        ("Withheld / Retenu", "withheld"),
        ("Witheld", "withheld"),
        ("Information withheld", "withheld"),
        ("Protected", "withheld"),
        ("Confidential", "withheld"),
        ("Names withheld (71,331 recipients)", "withheld"),
        ("Name(s) withheld", "withheld"),
        ("Province of Ontario (Names Withheld - 241 Recipients)", "withheld"),
        ("Transfer payments greater than $100,000 (3 recipients) Names withheld", "withheld"),
        ("NULL", "blank"),
        ("n/a", "blank"),
        ("#NAME?", "blank"),
        ("--", "blank"),
        ("H", "blank"),
        ("963", "blank"),
        ("2012-11-01 00:00:00", "blank"),
        ("4502918893", "blank"),  # a purchase order
        ("103521803RT0001", "blank"),  # a tax account
        ("W8486-173988", "blank"),  # a contract of National Defence
        (None, "blank"),
        ("Local Supplier", "category"),
        ("INDIVIDUAL X", "category"),
        ("Various", "category"),
        ("Multiple Suppliers Gatineau Que", "category"),
        ("Batch report", "many"),
        ("batch report / rapport en lots", "many"),
        ("Batch Rapport", "many"),
        ("BATCH REPORT VICTIMS OF CRIME (PAROLE COMPONENT)", "many"),
        ("Contracts for other government departments (252)", "many"),
        ("Transfer payments greater than $100,000 (7 recipients)", "many"),
    ],
)
def test_words_in_place_of_a_name_are_kept_as_a_kind(con, published, kind):
    assert read(con, published) == (None, kind)


def test_every_kind_has_words_on_the_site():
    assert {*NOT_STATED.values()} == {*NAME_KINDS}


@pytest.mark.parametrize(
    "published",
    [
        "Shoppers Confidential",
        "Media Classified Corporation",
        "Les Éditions Protégez-Vous",
        "Secretariat of the Haida Nation",
        "Multiple Sclerosis Society of Canada",
        "9046-6095",  # numbered companies, with nothing left once the digits are gone
        "3293479",
        "1362339-4",
        "株式会社",
        "The 519",
        "1967",
        "3M",
        "WATER-TECH",
        "ACCESS INFORMATION PROTECTED",  # stores records
        "Justice, Ottawa, Ontario (1 payee)",
        "Recoveries (9 recipients)",
        "Batchewana First Nation",
        "BatchBank Corp.",
        "Confidential Paternity Testing Centers of Canada Ltd.",
    ],
)
def test_a_name_with_such_a_word_in_it_is_kept_as_published(con, published):
    assert read(con, published) == (published, None)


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
    """An organization with 30 contracts: ten without a vendor's name, the largest, and twenty with one."""
    con = connect(tmp_path / "test.duckdb")
    con.execute(
        CONTRACTS.replace("vendor,", "vendor_name_kind, vendor,")
        + "SELECT 'federal', 'federal.contracts', i::VARCHAR, 'Dept', "
        "CASE WHEN i < 6 THEN 'withheld' WHEN i < 9 THEN 'blank' END, "  # and one from before kinds were kept
        "CASE WHEN i < 10 THEN NULL WHEN i < 20 THEN 'Large Ltd.' ELSE 'St Joseph''S ' || i END, "
        "DATE '2024-04-01' + (i * 12)::INTEGER, CASE WHEN i < 10 THEN 5e6 WHEN i < 20 THEN 3e6 ELSE 1e6 END, 'competitive' "
        "FROM range(30) t(i)"
    )
    # Contracts of the next year, so that this one is known to be complete.
    con.execute(
        CONTRACTS + "SELECT 'federal', 'federal.contracts', 'x' || i, 'Dept', 'Later', "
        "DATE '2025-04-01' + (i * 30)::INTEGER, 20000, 'competitive' FROM range(12) t(i)"
    )
    con.execute(
        GRANTS.replace("recipient,", "recipient_name_kind, recipient,")
        + "VALUES ('federal', 'federal.grants', 'g1', 'Dept', 'Fund', 'category', NULL, DATE '2024-05-01', 9e6), "
        # Two years of batch reports with a year between them missing, larger than any named recipient.
        "('federal', 'federal.grants', 'b1', 'Veterans', NULL, 'many', NULL, DATE '2022-04-01', 40e6), "
        "('federal', 'federal.grants', 'b2', 'Veterans', NULL, 'many', NULL, DATE '2024-04-01', 50e6), "
        "('federal', 'federal.grants', 'b3', 'Dept', 'Fund', 'many', NULL, DATE '2024-04-01', 10e6), "
        "('federal', 'federal.grants', 'g2', 'Dept', 'Fund', NULL, 'A school', DATE '2024-05-01', 2e6)"
    )
    # A division the City calls "Confidential", and an award with no division at all.
    con.execute(
        CONTRACTS.replace("organization,", "organization_name_kind, organization,") + "VALUES "
        "('toronto', 'toronto.non_competitive_contracts', 't1', 'withheld', NULL, 'Guard', DATE '2024-03-01', 4e6, 'non_competitive'), "
        "('toronto', 'toronto.awarded_contracts', 't2', NULL, NULL, 'Paver', DATE '2024-03-01', 5e6, 'competitive')"
    )
    con.execute(
        CONTRACTS
        + "SELECT 'toronto', 'toronto.awarded_contracts', 'y' || i, NULL, 'Later', DATE '2025-01-01' + (i * 30)::INTEGER, "
        "20000, 'competitive' FROM range(12) t(i)"
    )
    con.execute(
        "INSERT INTO core.load_log (source, core_table, row_count) VALUES ('federal.contracts', 'core.contracts', 42)"
    )
    con.close()
    return run_export("--only", "contracts,about")[1]


def test_a_vendor_without_a_name_is_in_totals_but_in_no_ranking(pages):
    contracts = pages["contracts"]
    vendors = contracts["top_vendors"]
    assert vendors["rows"][0]["label"] == "Large Ltd."
    assert vendors["apart"] is None
    assert [tuple(bar.values()) for bar in vendors["not_named"]] == [
        ("Name withheld by the publisher", 30_000_000, None, "6 contracts"),
        ("Not filled in", 20_000_000, None, "4 contracts"),
    ]
    recipients = contracts["top_recipients"]
    assert [(bar["label"], bar["value"]) for bar in recipients["rows"]] == [("A school", 2_000_000)]
    assert [(bar["label"], bar["value"]) for bar in recipients["not_named"]] == [
        (NAME_KINDS["category"].label, 9_000_000),
        (NAME_KINDS["many"].label, 100_000_000),
    ]
    row = next(row for row in contracts["organizations"]["rows"] if row["level"] == "federal")
    assert (row["value"], row["top_vendor"]) == (90_000_000, "Large Ltd.")
    # Of the $40 million whose vendor is known, not of the $90 million.
    assert row["top3_vendor_share"] == round(32 / 40, 4)
    caveat = next(row["caveat"] for row in pages["about"]["sources"] if row["source"] == "federal.contracts")
    assert "6 contracts, worth $30 million, with the vendor's name withheld by the publisher" in caveat
    assert "4 contracts, worth $20 million, with the vendor's name not filled in" in caveat


def test_batch_reports_have_a_chart_of_their_own_and_stay_in_the_totals(pages):
    contracts = pages["contracts"]
    chart = contracts["batch_reports"]
    assert chart["headline"].startswith("3 batch reports stand for $100 million of federal grants")
    assert chart["headline"].endswith("90% of it is from Veterans")
    lines = {line["label"]: dict(map(tuple, line["points"])) for line in chart["series"]}
    assert lines["Veterans"] == {"2022-04-01": 40e6, "2024-04-01": 50e6}
    assert lines["Dept"]["2024-04-01"] == 10e6
    first = contracts["batch_programs"]["rows"][0]
    assert (first["organization"], first["entries"], first["years"]) == ("Veterans", 2, "2022-23, 2024-25")
    assert (
        next(
            row["value"] for row in contracts["grants_by_organization"]["rows"] if row["label"] == "Veterans"
        )
        == 90e6
    )
    notes = {note["title"]: note for note in contracts["notes"] if note["about"] == "batch_reports"}
    assert notes["What a batch report is"]["source"]["url"].startswith("https://www.tbs-sct.canada.ca/")
    assert "no batch report of Veterans for 2023-24" in notes["A gap in the file"]["text"]


def test_each_row_without_a_name_says_why(pages):
    contracts = {row["contract_id"]: row for row in pages["contracts"]["contracts"]["rows"]}
    assert (contracts["0"]["vendor"], contracts["0"]["vendor_missing"]) == (
        None,
        "Name withheld by the publisher",
    )
    assert contracts["9"]["vendor_missing"] == "Not filled in"
    assert "vendor_missing" not in contracts["10"]
    assert contracts["20"]["vendor"] == "St Joseph's 20"  # only the capital after the apostrophe changes
    assert contracts["t2"]["organization_missing"] == "Not filled in"


def test_a_division_the_city_withholds_is_not_a_department_of_that_name(pages):
    (row,) = [row for row in pages["contracts"]["organizations"]["rows"] if row["level"] == "toronto"]
    assert (row["organization"], row["organization_missing"], row["value"]) == (
        None,
        "Name withheld by the publisher",
        4e6,
    )


def test_payees_without_a_name_are_an_amount_for_each_reason(tmp_path):
    from export.common import Database

    con = connect(tmp_path / "test.duckdb")
    con.execute(
        "CREATE TABLE core.organization_names AS SELECT 'federal' AS level, 'Dept' AS published_name, '1' AS organization_id"
    )
    con.execute(
        "INSERT INTO core.payments (level, source, period_start, organization, program, payee_name_kind, payee, amount) VALUES "
        "('federal', 's', DATE '2024-04-01', 'Dept', 'P', 'withheld', NULL, 60), ('federal', 's', DATE '2024-04-01', 'Dept', 'P', 'withheld', NULL, 10), "
        "('federal', 's', DATE '2024-04-01', 'Dept', 'P', NULL, NULL, 5), "
        "('federal', 's', DATE '2024-04-01', 'Dept', 'P', NULL, 'A', 20), ('federal', 's', DATE '2024-04-01', 'Dept', 'P', NULL, 'Accounts under $100,000', 5)"
    )
    con.close()
    db = Database(tmp_path / "test.duckdb")
    db.setup("named")
    (row,) = db.rows("explore_payees", {"source": "s", "shown": 10})
    assert (row["amount"], row["unnamed"], row["payee_count"]) == (100, 5, 1)
    assert [(kind, float(amount)) for kind, amount in row["not_named"]] == [("blank", 5), ("withheld", 70)]
    assert [name for name, _ in row["payees"]] == ["A"]
