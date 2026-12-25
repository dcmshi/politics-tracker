"""Money in politics, and what members bought and declared: made-up registers in, the site's files out.

Most of these are about privacy (DESIGN.md, section 3.5): who may be named, and which figures are too
thin to show.
"""

import csv
import json
import re
from datetime import date
from pathlib import Path

import pytest

from export import headlines as say
from export.common import Database
from export.config import BREAKS, FEWEST_CONTRIBUTIONS, OFFICES, PURCHASES
from export.private import SEED, known_names, organization
from ingest import accountability
from ingest.common import connect

DATA = Path(__file__).parents[1] / "web" / "static" / "data"
LOADED = "INSERT INTO core.load_log (source, core_table, row_count, loaded_at) VALUES ('x', 'y', 1, TIMESTAMP '2026-12-25')"


@pytest.fixture
def export_site(tmp_path, run_export):
    """Fill a database with SQL and export some pages with their lists."""

    def build(names, *statements):
        con = connect(tmp_path / "test.duckdb")
        con.execute(accountability.TABLES)
        for statement in (*statements, LOADED):
            con.execute(statement)
        con.close()
        return run_export("--only", names)[1]

    return build


# --- Who may be named -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("published", "shown"),
    [
        ("Example Foundation", "Example Foundation"),
        ("Ms. Jane Roe, Manager, Example Wellness Foundation", "Example Wellness Foundation"),
        ("Jane Roe o/a Example Solutions", "Example Solutions"),
        ("Centre for Examples and Tests (CET)", "Centre for Examples and Tests"),
        ("Taipei Economic and Cultural Office in Canada", "Taipei Economic and Cultural Office in Canada"),
        ("1234-5678 Québec Inc.", "1234-5678 Québec Inc"),
        ("Roe Holdings, Inc.", "Roe Holdings Inc"),
        ("Diabetes Canada", "Diabetes Canada"),
        # Private people, and names that do not say what they are.
        ("Jane Roe", None),
        ("ROE, JANE", None),
        ("Mr. John Roe & Ms. Jane Roe, acquaintances", None),
        ("Mayor Jane Roe City of Example", None),
        ("Jane Roe and Example Foundation", None),
        ("Jane Roe, Toronto, Canada", None),
        ("Jane Roe Consulting", None),
        ("Board of Directors of the Example Association and Jane Roe", None),
        ("Leslie Church", None),
        # Well-known companies, by ingest/seeds/known_organizations.csv.
        ("Amazon", "Amazon"),
        ("AMAZON.CA", "AMAZON.CA"),
        ("Rogers", "Rogers"),
        ("Staples Canada #131", "Staples Canada #131"),
        ("McDonald’s", "McDonald’s"),
        ("Costco (Jane Roe)", "Costco"),
        ("Example Foods (Canada) Ltd.", "Example Foods (Canada) Ltd."),
        ("Jane Rogers", None),
        ("ROGERS, JANE", None),
        ("Rogers Jane", None),
        ("McDonald", None),
        ("", None),
        (None, None),
    ],
)
def test_only_organizations_are_named(published, shown):
    assert organization(published) == shown


@pytest.fixture(scope="module")
def known(tmp_path_factory):
    """Lists of vendors and of people's names, as the export reads them."""
    path = tmp_path_factory.mktemp("names") / "test.duckdb"
    con = connect(path)
    con.execute(
        "INSERT INTO core.public_salaries (level, source, year, last_name, first_name, salary) "
        "SELECT 'ontario', 'x', 2025, last_name, first_name, 1 FROM (VALUES ('Smith'), ('Star'), ('Roe'), ('Doe'), ('Poe')) a(last_name), "
        "(VALUES ('John'), ('Jane')) b(first_name)"
    )
    # Ten companies called Photography, and fifty called Star, which is also two people's last name.
    vendors = [f"Company{i} Photography Ltd." for i in range(10)] + [
        f"Company{i} Star Inc." for i in range(50)
    ]
    vendors += [
        "John Smith Photography",
        "J. Smith Photography",
        "Smith Photography",
        "Zorblat",
        "Smith",
        "Quux Wibble",
    ]
    con.execute(
        "INSERT INTO core.payments (level, source, payee, payment_type) VALUES ('ontario', 'ontario.payments', 'Morning Star', 'vendor')"
    )
    con.executemany(
        "INSERT INTO core.contracts (level, source, vendor, value) VALUES ('federal', 'federal.contracts', ?, 1)",
        [[name] for name in vendors],
    )  # fmt: skip
    con.close()
    return known_names(Database(str(path)))


@pytest.mark.parametrize(
    ("published", "shown"),
    [
        ("Smith Photography", True),  # a vendor, with a word that companies end their names with
        ("Morning Star", True),
        ("Zorblat", True),  # a vendor whose name nobody has
        ("John Smith Consulting Inc.", True),
        ("John Smith", False),
        ("J. Smith", False),
        ("Smith", False),
        ("John Smith Photography", False),  # someone working under their own name, though a vendor
        ("J. Smith Photography", False),
        ("Quux Wibble", False),  # a vendor, but nothing says that it is no person
        ("Roe Photography", False),  # not a vendor, and has a last name in it
        ("SMITH, PHOTOGRAPHY", False),
    ],
)
def test_vendors_are_named_unless_they_may_be_a_person(known, published, shown):
    assert bool(organization(published, known)) == shown


def test_the_lists_are_needed_to_know_vendors(tmp_path):
    con = connect(tmp_path / "test.duckdb")
    con.close()
    assert known_names(Database(str(tmp_path / "test.duckdb"))) is None


def test_every_well_known_company_is_found_by_its_own_name():
    with SEED.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    names = [row["name"] for row in rows]
    assert names == sorted(set(names), key=lambda name: name.removeprefix("The ").casefold())
    assert all(row["match"] in {"start", "whole"} and row["evidence"] for row in rows)
    assert [name for name in names if organization(name) is None] == []


# --- Contributions -----------------------------------------------------------------------

GIFT = "INSERT INTO core.donations (level, source, recipient_type, recipient, party, district, year, period_end, donor_class, amount, return_status, counted_elsewhere) "


def gifts(
    count,
    party,
    amount,
    year=2025,
    kind="party",
    donor="individual",
    status="filed",
    twice=False,
    riding=None,
):
    where = f"'{riding}'" if riding else "NULL"
    return (
        f"{GIFT} SELECT 'federal', 'donations.elections_canada', '{kind}', '{party} recipient', '{party}', {where}, {year}, "
        f"make_date({year}, 12, 31), '{donor}', {amount}, '{status}', {twice} FROM range({count})"
    )


def test_contributions_are_counted_once_and_thin_figures_are_folded(export_site):
    pages = export_site(
        "politics_money",
        gifts(10, "Liberal Party of Canada", 100),
        gifts(10, "Liberal Party", 50, year=2024),  # the same party under an older name
        gifts(6, "New Democratic Party", 300),
        gifts(1, "Liberal Party of Canada", 7777, twice=True),  # handed on: in another return too
        gifts(2, "Tiny Party", 4321),
        gifts(1, "Small Party", 5),
        gifts(9, "Liberal Party of Canada", 1000, year=2026, status="interim"),
    )
    page = pages["politics_money"]
    bars = {row["label"]: row["value"] for row in page["party_ranking"]["rows"]}
    # Three gifts are too few for the last bar too, so they are not shown at all.
    assert bars == {"NDP": 1800, "Liberal": 1000}
    lines = {line["label"]: dict(line["points"]) for line in page["parties_over_time"]["nominal"]}
    assert lines["Liberal"] == {"2024-01-01": 500, "2025-01-01": 1000}
    assert not {"4321", "8642", "7777"} & set(re.findall(r"\d+", json.dumps(page)))
    assert "2026 is left out" in page["party_ranking"]["sources"][0]["caveat"]


def test_other_parties_are_one_bar_when_there_are_enough_gifts(export_site):
    pages = export_site(
        "politics_money", gifts(9, "Big Party", 100), *(gifts(4, f"Party {n}", 10) for n in range(3))
    )
    rows = pages["politics_money"]["party_ranking"]["rows"]
    assert [(row["label"], row["value"]) for row in rows] == [("Big Party", 900), ("All other parties", 120)]


def test_kinds_of_recipient_and_donor(export_site):
    pages = export_site(
        "politics_money",
        gifts(5, "Big Party", 100, year=2003, donor="business"),
        gifts(4, "Big Party", 10, year=2003, donor="union"),  # too few to stand alone
        gifts(5, "Big Party", 10, year=2003),
        gifts(5, "Big Party", 100),
        gifts(1, "Big Party", 900, donor="small_total"),
        gifts(5, "Big Party", 20, kind="leadership_contestant", year=2003),
        gifts(5, "Big Party", 30, kind="leadership_contestant", year=2005),
        gifts(2, "Big Party", 30, kind="leadership_contestant", year=2006),
    )
    page = pages["politics_money"]
    donors = {line["key"]: dict(line["points"]) for line in page["donors_to_parties"]["series"]}
    assert donors["individual"] == {"2003-01-01": 50, "2025-01-01": 1400}
    assert donors["organization"]["2003-01-01"] == 40 and "union" not in donors
    contest = {line["key"]: dict(line["points"]) for line in page["recipient_types"]["nominal"]}[
        "leadership_contestant"
    ]
    # No contest is no money; a contest with too few gifts is not known.
    assert (contest["2004-01-01"], contest["2005-01-01"], contest["2006-01-01"]) == (0, 150, None)
    assert "2003, the last year they could" in page["donors_to_parties"]["headline"]
    cuts = [event["date"][:4] for event in page["parties_over_time"]["events"]]
    assert (
        cuts
        == [str(found.day.year) for found in BREAKS["donations.elections_canada"]]
        == ["2004", "2007", "2015"]
    )


def test_ridings_list_no_row_with_few_gifts(export_site):
    pages = export_site(
        "politics_money",
        gifts(6, "Big Party", 100),
        gifts(6, "Big Party", 100, kind="riding_association", riding="North--South"),
        gifts(FEWEST_CONTRIBUTIONS - 1, "Big Party", 999, kind="riding_association", riding="East"),
    )
    (row,) = pages["politics_money/ridings"]["rows"]
    assert (row["riding"], row["amount"], row["contributions"]) == ("North–South", 600, 6)
    assert pages["politics_money"]["record_lists"]["ridings"] == 1
    assert [bar["label"] for bar in pages["politics_money"]["top_ridings"]["rows"]] == ["North–South"]


def test_public_support_is_another_count_than_contributions(export_site):
    pay = "INSERT INTO core.payments (level, source, fiscal_year, period_start, period_end, organization, program, payee, amount) VALUES "
    pages = export_site(
        "politics_money",
        gifts(6, "Big Party", 100),
        pay
        + "('federal', 'public_accounts.transfer_payments', '2014-15', '2014-04-01', '2015-03-31', 'Office of the Chief Electoral Officer', 'Quarterly allowance', 'A', 50), "
        "('federal', 'public_accounts.transfer_payments', '2015-16', '2015-04-01', '2016-03-31', 'Office of the Chief Electoral Officer', 'Reimbursement of costs', 'A', 90), "
        "('federal', 'public_accounts.transfer_payments', '2016-17', '2016-04-01', '2017-03-31', 'Office of the Chief Electoral Officer', 'Reimbursement of costs', 'A', -10), "
        "('federal', 'public_accounts.transfer_payments', '2016-17', '2016-04-01', '2017-03-31', 'Elsewhere', 'Reimbursement of costs', 'A', 5000), "
        "('ontario', 'ontario.payments', '2016-17', '2016-04-01', '2017-03-31', 'Office Of The Chief Electoral Officer', NULL, 'Green Party Of Ontario.....', 7), "
        "('ontario', 'ontario.payments', '2016-17', '2016-04-01', '2017-03-31', 'Office Of The Chief Electoral Officer', NULL, 'A Printer Inc', 7000)",
        "INSERT INTO core.finances (level, source, period_start, period_end, grain, statement, item, kind, measure, is_total, amount, basis) VALUES "
        "('federal', 'federal_finances.tax_expenditures', '2024-01-01', '2024-12-31', 'year', 'Tax expenditure', 'Political Contribution Tax Credit', 'flow', 'estimate', true, 35e6, 'tax_expenditures'), "
        "('federal', 'federal_finances.tax_expenditures', '2025-01-01', '2025-12-31', 'year', 'Tax expenditure', 'Political Contribution Tax Credit', 'flow', 'planned', true, 45e6, 'tax_expenditures')",
    )
    page = pages["politics_money"]
    lines = {line["key"]: dict(line["points"]) for line in page["public_support"]["nominal"]}
    assert lines["election_costs"] == {"2015-04-01": 90, "2016-04-01": -10}
    assert lines["allowance"] == {"2014-04-01": 50}
    (green,) = page["ontario_support"]["nominal"]
    assert (green["label"], green["points"]) == ("Green", [["2016-04-01", 7]])
    assert (
        page["tax_credit"]["partial_after"] == "2025-01-01"
        and "$35 million in 2024" in page["tax_credit"]["headline"]
    )
    bases = {
        ref["basis"]["label"]
        for block in ("party_ranking", "public_support", "tax_credit")
        for ref in page[block]["sources"]
    }
    assert len(bases) == 3


# --- Declarations ------------------------------------------------------------------------------

ETHICS = """
    INSERT INTO core.ethics_disclosures (level, source, declaration_id, person_name, role, kind, rules, counterpart, description, place,
        value, disclosed_date)
    VALUES ('federal', 'disclosures.federal_ethics', '1', 'Élise Member', 'Member of Parliament', 'sponsored_travel', 'Code',
            'Example Society', 'With Pat Private', 'Paris', NULL, '2025-06-01'),
        ('federal', 'disclosures.federal_ethics', '2', 'Elise Member', NULL, 'gift', 'Act', 'Mr. Pat Private', 'Book', NULL, NULL, '2025-06-02'),
        ('federal', 'disclosures.federal_ethics', '3', 'Sam Staff', NULL, 'gift', 'Act', 'Example Society', 'Pen', NULL, NULL, '2025-06-02'),
        ('federal', 'disclosures.federal_ethics', '4', 'Sam Staff', 'Policy Advisor', 'penalty', 'Act', NULL, 'Late', NULL, 200, '2025-07-02'),
        ('federal', 'disclosures.federal_ethics', '5', 'Bo Board', 'Permanent Member', 'order', 'Act', NULL, 'Order', NULL, NULL, '2025-07-02'),
        -- The same name as a member, long before that member was elected.
        ('federal', 'disclosures.federal_ethics', '6', 'Elise Member', 'Assistant', 'recusal', 'Act', NULL, 'x', NULL, NULL, '2015-06-02'),
        ('federal', 'disclosures.federal_ethics', '7', 'Elise Member', NULL, 'gift', 'Act', NULL, 'x', NULL, NULL, '2026-06-02')
"""
MEMBERS = """
    INSERT INTO core.member_terms (level, person_id, person_name, start_date, date_basis)
    VALUES ('federal', '1', 'Élise Member', '2021-09-20', 'person'), ('ontario', '2', 'Janet Q. Doe', '2018-06-07', 'person'),
        ('ontario', '3', 'Dave Smith', '2018-06-07', 'person'), ('ontario', '4', 'David Smith', '2022-06-02', 'person')
"""
LEADERS = """
    INSERT INTO core.governments (level, start_date, leader, leader_title) VALUES ('federal', '2025-03-14', 'Élise Member', 'Prime Minister')
"""
# Four quarters of one MP's published totals; staff pay in the newest makes them a sitting member.
TOTALS = """
    INSERT INTO core.expenses (level, source, person_name, role, category, period_start, period_end, amount)
    SELECT 'federal', 'parliament.commons_expenses', 'Member, Hon. Élise', 'mp', c, DATE '2025-04-01' + to_months((3 * q)::INTEGER),
        DATE '2025-06-30' + to_months((3 * q)::INTEGER), CASE c WHEN 'staff_salaries' THEN 50000 ELSE 1000 END
    FROM range(0, 4) b(q), (VALUES ('staff_salaries'), ('travel'), ('contracts')) d(c)
"""
LINES = """
    CREATE TABLE raw.commons_expense_details AS
    SELECT kind, 'Member, Élise' AS person_name, '2026-' || (q + 1) AS quarter, DATE '2025-05-01' AS start_date, NULL::DATE AS end_date,
        supplier, description, NULL AS location, NULL AS traveller_type, NULL AS claim, amount::DOUBLE AS amount, 'f' AS source_file
    FROM range(0, 4) b(q), (VALUES ('travel', NULL, 'Secondary Residence', 1000), ('contract', 'ROE, JANE', 'Office Rental', 600),
        ('contract', 'Example Media Inc.', 'Advertising', 400)) d(kind, supplier, description, amount)
    -- The travel report of one quarter is missing.
    WHERE NOT (kind = 'travel' AND q = 1)
"""


def test_only_elected_people_are_named_and_no_free_text_is_kept(export_site):
    pages = export_site("politicians", MEMBERS, LEADERS, ETHICS, TOTALS, LINES)
    text = json.dumps(pages, ensure_ascii=False)
    for private in ("Pat Private", "Sam Staff", "Bo Board", "ROE, JANE", "Jane Roe"):
        assert private not in text
    (trip,) = pages["politicians/trips"]["rows"]
    assert (trip["name"], trip["sponsor"], trip["place"]) == ("Élise Member", "Example Society", "Paris")
    member = pages["politicians/members/mp-elise-member"]
    assert [row["kind"] for row in member["declarations"]["rows"]] == ["gift", "gift", "sponsored_travel"]
    assert pages["politicians"]["people"]["rows"][0]["file"] == "mp-elise-member"
    page = pages["politicians"]
    # The year under way is left out, and so is what staff declared.
    counts = {line["key"]: line["points"] for line in page["declarations_by_kind"]["nominal"]}
    assert counts["gift"] == [["2025-01-01", 1]] and counts["sponsored_travel"] == [["2025-01-01", 1]]
    beside = next(note["text"] for note in page["notes"] if note["about"] == "declarations_by_kind")
    assert (
        "100% of the gifts were declared by the prime minister" in beside
        and "made 1 more that year" in beside
    )
    offices = {row["label"]: (row["value"], row["note"]) for row in page["penalties_by_office"]["rows"]}
    assert offices["Ministers’ staff"] == (1, "no compliance orders; penalties of $200 in all")
    assert offices["Members of boards, tribunals and commissions"][0] == 0


def test_a_missing_report_is_a_gap_and_not_a_zero(export_site):
    pages = export_site("politicians", MEMBERS, LEADERS, TOTALS, LINES)
    page = pages["politicians"]
    lines = {line["key"]: dict(line["points"]) for line in page["purchases_over_time"]["nominal"]}
    assert lines["ottawa_travel"] == {
        "2025-04-01": 1000,
        "2025-07-01": None,
        "2025-10-01": 1000,
        "2026-01-01": 1000,
    }
    assert lines["office_space"]["2025-07-01"] == 600
    assert "87.5% of those totals" in page["purchases"]["sources"][0]["caveat"]
    assert "July to September 2025" in page["purchases"]["sources"][0]["caveat"]
    member = pages["politicians/members/mp-elise-member"]
    rows = {row["purchase"]: row for row in member["purchases"]["rows"]}
    assert rows["Office space"]["amount"] == 2400 and not rows["Office space"]["is_incomplete"]
    assert rows["Travel to Ottawa and lodging there"]["is_incomplete"]
    suppliers = {row["purpose"]: row["supplier"] for row in member["largest"]["rows"]}
    assert suppliers == {
        "Secondary Residence": None,
        "Office Rental": None,
        "Advertising": "Example Media Inc",
    }
    assert pages["politicians/largest_purchases"]["rows"][0]["amount"] == 1000


def test_ontario_claims_name_only_members_and_stay_apart_from_theirs(export_site):
    claim = """
        INSERT INTO core.expenses (level, source, person_name, role, organization, period_start, period_end, category, amount)
        VALUES ('ontario', 'disclosures.ontario_expenses', 'DOE, JAN', 'minister', 'Health', '2024-04-10', '2024-05-02', 'travel', 10),
            ('ontario', 'disclosures.ontario_expenses', 'LOE, FAY', 'minister', 'Health', '2024-05-01', '2024-05-02', 'travel', 30),
            ('ontario', 'disclosures.ontario_expenses', 'SMITH, DAVID', 'minister', 'Mines', '2024-05-01', '2024-05-02', 'travel', 60),
            ('ontario', 'disclosures.ontario_expenses', 'POE, CY', 'staff', 'Health', '2025-03-31', '2025-03-31', 'hospitality', 5),
            ('ontario', 'disclosures.ontario_expenses', 'DOE, JAN', 'minister', 'Health', '2025-05-01', '2025-05-02', 'travel', 999),
            ('ontario', 'legislatures.mpp_expenses', 'Janet Q. Doe', 'mpp', NULL, '2024-05-01', '2024-05-31', 'travel', 40)
    """
    pages = export_site("politicians", MEMBERS, LEADERS, claim)
    ministers = pages["politicians/ontario_ministers"]
    # "David" could be two members by its first letters; the exact name decides.
    assert [(row["name"], row["total"]) for row in ministers["rows"]] == [
        ("David Smith", 60),
        ("Janet Q. Doe", 10),
    ]
    assert "hold 70% of what is published" in ministers["sources"][0]["caveat"]
    assert "LOE" not in json.dumps(pages) and "POE" not in json.dumps(pages)
    page = pages["politicians"]
    # The year under way is left out: its claims are still coming in.
    assert {line["key"]: line["points"][-1] for line in page["ontario_claims"]["series"]}["ministers"] == [
        "2024-04-01",
        100,
    ]
    (difference,) = page["differences"]
    assert [(row["amount"], row["here"]) for row in difference["rows"]] == [(105, True), (40, False)]
    assert len({row["basis"]["label"] for row in difference["rows"]}) == 2


def test_senate_contracts_are_listed_once(export_site):
    contracts = """
        CREATE TABLE raw.senate_contracts AS SELECT * FROM (VALUES
            (DATE '2024-01-01', DATE '2024-03-31', 'Services', 'Example Services Inc.', 'April 1, 2023 to March 31, 2024', 100.0, 100.0, NULL, 'a'),
            (DATE '2024-04-01', DATE '2024-06-30', 'Services', 'Example Services Inc.', 'April 1, 2023 to March 31, 2025', 100.0, 250.0, NULL, 'b'),
            (DATE '2024-04-01', DATE '2024-06-30', 'Interpretation', 'ROE, JANE', 'May 1, 2024 to May 2, 2024', 9.0, 9.0, NULL, 'b'))
            AS t(period_start, period_end, subject, vendor, contract_period, original_value, current_value, comment, source_file)
    """
    rows = export_site("politicians", MEMBERS, LEADERS, contracts)["politicians/senate_contracts"]["rows"]
    assert [(row["supplier"], row["current_value"]) for row in rows] == [
        ("Example Services Inc", 250),
        (None, 9),
    ]


# --- Rules and sentences ------------------------------------------------------------------------


def test_every_kind_has_a_rule_that_takes_the_rest():
    assert OFFICES[-1][2] == ""
    for kind in ("travel", "hospitality", "contract"):
        assert [pattern for _, _, kinds, pattern in PURCHASES if kind in kinds][-1] == ""


def test_sentences_without_data_are_left_out():
    for rule in (
        say.party_lines,
        say.recipients,
        say.gift_sizes,
        say.public_costs,
        say.tax_credit,
        say.lobbyists,
        say.declared,
    ):
        assert rule(None) is None
    assert say.party_money(None, 0, 0) is None and say.penalties(None, 0) is None
    assert say.last_business_year(None, "parties") is None


# --- What is published --------------------------------------------------------------------------

PUBLISHED = [
    *DATA.glob("politics_money*.json"),
    *DATA.glob("politics_money/*.json"),
    *DATA.glob("politicians/**/*.json"),
    *DATA.glob("transportation/*.json"),
    DATA / "health.json",
    *(DATA.parent / "summaries").glob("politics_money.md"),
]
POSTAL_CODE = re.compile(r"\b[A-CEGHJ-NPR-TVXY]\d[A-CEGHJ-NPR-TV-Z][ -]?\d[A-CEGHJ-NPR-TV-Z]\d\b")


@pytest.mark.parametrize(
    "path", [path for path in PUBLISHED if "sample" not in path.parts], ids=lambda path: path.stem
)
def test_published_files_hold_no_address(path):
    text = path.read_text(encoding="utf-8")
    assert not POSTAL_CODE.search(text)
    assert not re.search(r"[\w.]+@[\w-]+\.\w+", text)


def test_published_ridings_rest_on_enough_contributions():
    rows = json.loads((DATA / "politics_money" / "ridings.json").read_text(encoding="utf-8"))["rows"]
    assert min(row["contributions"] for row in rows) >= FEWEST_CONTRIBUTIONS
    assert {key for row in rows for key in row} == {
        "year",
        "riding",
        "party",
        "recipient",
        "amount",
        "contributions",
    }


def test_published_figures_are_dated():
    page = json.loads((DATA / "politics_money.json").read_text(encoding="utf-8"))
    assert date.fromisoformat(page["party_ranking"]["sources"][0]["as_of"]).year == int(
        page["party_ranking"]["period_label"]
    )
