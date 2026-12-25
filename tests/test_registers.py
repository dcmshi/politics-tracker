"""Loaders of the registers, run on tiny made-up files laid out like the published ones.

No name here belongs to a real person.
"""

import json
import zipfile
from datetime import date
from decimal import Decimal

import pytest

from export import facts
from export.common import Database
from export.sources import LICENCES, SOURCES
from ingest import disclosures, donations, lobbying
from ingest.accountability import riding_key

# --- Federal contributions ----------------------------------------------------------

CURRENT = (
    "Political Entity,Recipient ID,Recipient,Recipient last name,Recipient first name,Recipient middle initial,"
    "Political Party of Recipient,Electoral District,Electoral event,Fiscal/Election date,Form ID,Financial Report,"
    "Part Number of Return,Financial Report part,Contributor type,Contributor name,Contributor last name,"
    "Contributor first name,Contributor middle initial,Contributor City,Contributor Province,"
    "Contributor Postal code,Contribution Received date,Monetary amount,Non-Monetary amount,"
    "Contribution given through,Leadership contestant"
)
CLOSED = (
    '"Political Entity","Recipient ID","Recipient","Political Party","Electoral event","Fiscal date",'
    '"Financial Report","Financial Report part","Contributor type"," Contributor name","Contribution amount"'
)


def gift(entity, number, recipient, day, report, amount, part="2a", kind="Individuals", donor="Doe, Jan"):
    """One row of the current federal files; the return names are the published ones."""
    return (
        f"{entity},{number},{recipient},,,,Example Party,Sample Riding,Annual,{day},1,{report},{part},Details,"
        f'{kind},"{donor}",Doe,Jan,,Sampleville,ON,K1A 0A1,2023-03-04,         {amount},             .00,,'
    )


@pytest.fixture
def federal_files(raw_dir):
    folder = raw_dir / "page_links" / "elections_canada_contributions"
    folder.mkdir(parents=True)

    def write(name, header, rows, encoding="utf-8"):
        with zipfile.ZipFile(folder / f"{name}.zip", "w") as archive:
            archive.writestr(
                f"PoliticalFinance/{name}.csv", "\r\n".join([header, *rows, ""]).encode(encoding)
            )

    return write


def test_federal_contributions_are_taken_from_one_return_each(con, federal_files, rows):
    party, contest = "Registered parties", "Leadership contestants"
    annual, quarterly = "Registered Party Financial Transactions Return (2019)", "Quarterly Return (2019)"
    campaign, weekly = "Leadership Campaign Return (2019)", "Leadership Campaign Weekly Financial Report"
    small = "Contributions of $200 or less/contributions de 200 $ ou moins"
    filed = [
        gift(party, 1, "Example Party", "2023-12-31", annual, 300),
        gift(party, 2, "Example Party", "2023-03-31", quarterly, 300),
        gift(party, 3, "Example Party", "2024-12-31", annual, 40),
        gift(party, 3, "Example Party", "2024-12-31", annual, 25, part="2b"),
        gift(party, 4, "Example Party", "2025-03-31", quarterly, 7),
        gift(party, 5, "Example Party", "2025-06-30", quarterly, 8),
        gift(contest, 6, "Roe", "2024-05-05", campaign, 25, part="2b"),
        gift(contest, 6, "Roe", "2024-05-05", weekly, 25, part="2b"),
    ]
    reviewed = [
        gift(party, 1, "Example Party", "2023-12-31", annual, 310),
        gift(party, 1, "Example Party", "2023-12-31", annual, 900, donor=small),
    ]
    federal_files("od_cntrbtn_de_e", "\ufeff" + CURRENT, filed)
    federal_files("od_cntrbtn_audt_e", "\ufeff" + CURRENT, reviewed)
    donations.load_elections_canada(con)

    found = rows(con, "SELECT * FROM core.donations ORDER BY period_end, recipient_type, amount")
    assert [(r["year"], r["recipient_type"], int(r["amount"]), r["return_status"]) for r in found] == [
        (2023, "party", 310, "reviewed"),
        (2023, "party", 900, "reviewed"),
        (2024, "leadership_contestant", 25, "filed"),  # not also from the weekly report
        (2024, "party", 25, "filed"),
        (2024, "party", 40, "filed"),
        # No annual return yet, so the quarters stand in for it.
        (2025, "party", 7, "interim"),
        (2025, "party", 8, "interim"),
    ]
    # The money a party hands on to a contestant is marked, so that a sum has it once.
    assert [r["counted_elsewhere"] for r in found] == [False, False, False, True, False, False, False]
    assert [r["donor_class"] for r in found[:2]] == ["individual", "small_total"]
    assert found[0]["donation_date"] == date(2023, 3, 4)
    assert con.execute("SELECT count(*) FROM raw.federal_contributions").fetchone() == (10,)


def test_no_donor_name_or_address_leaves_raw(con, federal_files):
    federal_files("od_cntrbtn_de_e", CURRENT, [gift("Candidates", 1, "Roe", "2021-09-20", "Return", 5)])
    donations.load_elections_canada(con)
    text = str(con.execute("SELECT * FROM core.donations").fetchall())
    assert "Doe" not in text and "Sampleville" not in text and "K1A" not in text
    columns = {row[0] for row in con.execute("DESCRIBE raw.federal_contributions").fetchall()}
    assert "contributor" in columns
    assert not {c for c in columns if "city" in c or "postal" in c or "address" in c}


def test_closed_federal_files_and_kinds_of_donor(con, federal_files, rows):
    kinds = {
        "Businesses / Commercial organizations": "business",
        "Corporations without share capital": "other_organization",
        "Syndicats": "union",
        "Unincorporated organizations or associations": "other_organization",
        "Registered parties": "other_organization",
        "Governments": "government",
    }
    federal_files(
        "party_annual_1993-2000_contributors_e",
        CLOSED,
        [
            f'"Registered Party","600","Bloc Québécois","Bloc Québécois","Annual","1993-12-31",'
            f'"Returns","Contributions","{kind}","Example","{amount}.00"'
            for amount, kind in enumerate(kinds, start=1)
        ],
        encoding="cp1252",
    )
    donations.load_elections_canada(con)
    found = rows(con, "SELECT * FROM core.donations ORDER BY amount")
    assert [row["donor_class"] for row in found] == list(kinds.values())
    assert found[0]["recipient"] == "Bloc Québécois"
    # What a party gave a candidate was first given to the party.
    assert [row["counted_elsewhere"] for row in found] == [False] * 4 + [True, False]


def test_a_new_federal_column_stops_the_loader(con, federal_files):
    federal_files("od_cntrbtn_de_e", CURRENT + ",Home phone", ["x," * 27 + "1"])
    with pytest.raises(ValueError, match="Home phone"):
        donations.load_elections_canada(con)


def test_ontario_contributions(con, raw_dir, rows):
    header = (
        '"Contributor","Recipient","Recipient Type","Electoral District","Party Abbreviation","Party Name",'
        '"Event","Year","Data Source","Statement Type","Amount","Deposit Date","Disclosure Received","Aggregate Amount",'
    )

    def row(recipient, kind, year, source, amount, day=""):
        return (
            f'"DOE, JAN","{recipient}","{kind}","001 - Ajax--Pickering","EX","Example Party","{year} Annual Period",'
            f'"{year}","{source}","AR10","{amount}","{day}","","",'
        )

    files = {
        "CS": [
            row("Example Party", "Party", 2024, "Final", "$1,910.00"),
            row("Example Party", "Party", 2025, "As Submitted", "$150.00"),
            row("Roe", "Candidate", 2026, "As Submitted", "$75.00"),  # a by-election
        ],
        "RTD": [
            row("Example Party", "Party", 2025, "RTD", "$150.00", "May 01, 2025"),
            row("Example Party", "Party", 2026, "RTD", "$200.00", "May 01, 2026"),
        ],
    }
    for folder, lines in files.items():
        path = raw_dir / "elections_ontario" / folder / f"{folder}-en-AllYears.zip"
        path.parent.mkdir(parents=True)
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("contributions.csv", "\r\n".join([header, *lines, ""]))
    donations.load_elections_ontario(con)
    assert rows(con, "SELECT * FROM core.donations") == []  # held: see test_held.py
    final, submitted, candidate, early = rows(
        con, "SELECT * FROM held.donations ORDER BY year, return_status"
    )
    assert (final["amount"], final["return_status"]) == (Decimal("1910.00"), "reviewed")
    assert (final["district"], final["donor_class"]) == ("Ajax--Pickering", "unknown")
    assert (submitted["recipient_type"], submitted["return_status"]) == ("party", "filed")
    assert (candidate["recipient_type"], candidate["amount"]) == ("candidate", Decimal("75.00"))
    # Early reports count only for years in which no recipient of that kind has filed.
    assert (early["year"], early["return_status"], early["donation_date"]) == (
        2026,
        "interim",
        date(2026, 5, 1),
    )


# --- Ontario lobbyists ---------------------------------------------------------------

PREFIX = "BodyContent_ucRegistrationSubmit_"


def test_ontario_lobbyists(con, raw_dir, rows):
    folder = raw_dir / "ontario_lobbyists"
    (folder / "list").mkdir(parents=True)
    (folder / "registrations").mkdir()

    def listing(*registrations):
        cells = "".join(
            f"<tr class='rgRow'>{''.join(f'<td>{c}</td>' for c in r)}</tr>" for r in registrations
        )
        return f"<table>{cells}</table><p>3 items in 2 pages</p>"

    consultant = ("Jan Doe", "12-24-2026", "Client Inc.", "Firm Ltd.", "Consultant Lobbyist", "CL1-1", "")
    in_house = ("Bo Roe", "12-20-2026", "&nbsp;", "Example Org", "In-house Organization", "OL2-2", "")
    company = (
        "Cy Poe",
        "12-01-2026",
        "&nbsp;",
        "Example Co",
        "In-house Persons &amp; Partnerships",
        "PP3-3",
        "",
    )
    (folder / "list" / "active-0001.html").write_text(listing(consultant, in_house), encoding="utf-8")
    # The list moved while it was read, so one registration is on both pages.
    (folder / "list" / "active-0002.html").write_text(listing(in_house, company), encoding="utf-8")
    (folder / "registrations" / "CL1-1.html").write_text(
        f"""<span id="{PREFIX}ProfileInformation_lblRegistrationNumberValue">CL1-1</span>
        <span id="{PREFIX}ProfileInformation_lblInitialFilingDateValue">2024-05-01</span>
        <span id="{PREFIX}ProfileInformation_lblPostalCodeZip2Value">M5H 3B7</span>
        <span id="{PREFIX}SubjectMatters_lblSubjectMatter">Health<br>Hospitals;Energy;</span>
        <span id="{PREFIX}LobbyingActivity_ucPolicyProgram_txtGoalDescription">Better screening.</span>
        <span id="{PREFIX}LobbyingActivity_ucBill_txtGoalDescription">Amend Bill 1.</span>
        <td id="{PREFIX}LobbyingActivity_ucPolicyProgram_cellMinistries">Ministries</td>
        <td id="{PREFIX}LobbyingActivity_ucPolicyProgram_cellMinistriesItems">Ministry of Health<br>Ministry of Finance<br></td>
        <td id="{PREFIX}LobbyingActivity_ucBill_cellMinistriesItems">Ministry of Health<br>-<br></td>
        <td id="{PREFIX}LobbyingActivity_ucBill_cellMPPItems">Office of the Member for Ajax<br></td>""",
        encoding="utf-8",
    )
    lobbying.load_ontario(con)
    one, two, three = rows(con, "SELECT * FROM core.lobbying_registrations ORDER BY registration_id")
    assert (one["client"], one["lobbyist_firm"], one["lobbyist_type"]) == (
        "Client Inc.",
        "Firm Ltd.",
        "consultant",
    )
    assert (one["start_date"], one["changed_date"]) == (date(2024, 5, 1), date(2026, 12, 24))
    assert set(one["goal"].split("\n")) == {"Better screening.", "Amend Bill 1."}
    assert (two["client"], two["lobbyist_firm"], two["goal"]) == ("Example Org", None, None)
    assert three["lobbyist_type"] == "in_house_corporation"
    subjects = con.execute("SELECT subject FROM core.lobbying_subjects ORDER BY ALL").fetchall()
    assert subjects == [("Energy",), ("Health",), ("Hospitals",)]
    # A target named under two activities is one target.
    assert con.execute("SELECT target_type, target FROM core.lobbying_targets ORDER BY ALL").fetchall() == [
        ("member", "Office of the Member for Ajax"),
        ("ministry", "Ministry of Finance"),
        ("ministry", "Ministry of Health"),
    ]
    # Lobbyists' names stay in raw, and their addresses are nowhere.
    assert "Jan Doe" not in str([one, two, three])
    assert "M5H" not in str(con.execute("SELECT * FROM raw.ontario_lobbyist_registrations").fetchall())


def test_a_registration_saved_under_the_wrong_number_is_refused(tmp_path):
    path = tmp_path / "CL1-1.html"
    path.write_text(f'<p id="{PREFIX}lblRegistrationNumberValue">CL9-9</p>', encoding="utf-8")
    with pytest.raises(ValueError, match="CL9-9"):
        lobbying.registration(path)


# --- Federal ethics registry -----------------------------------------------------------


def card(number, kind, who, fields, badge="", rules="Conflict of Interest Act"):
    terms = "".join(f"<dt>{name}</dt>\n<dd>{value}</dd>" for name, value in fields.items())
    mark = f'<span class="badge bg-warning">{badge}</span>' if badge else ""
    return f"""<div class="card h-100"><div class="card-header">
        <a href="/en/public-registry/Details?declarationId={number}">Title</a>{mark}</div>
        <div class="card-body"><div class="col-12 card-body-title">{who}</div><dl>{terms}</dl>
        <div>{rules}</div><span class="badge bg-secondary">{kind}</span></div>
        <div class="card-footer">Disclosed on December 3, 2026</div></div>"""


def test_federal_ethics(con, raw_dir, rows):
    pages = {
        "gifts-act-cbb2": [
            card(
                "g1",
                "Gifts (Act)",
                "Jan Doe",
                {"Nature": "A watch", "Source": "A State", "Gift received date": "December 1, 2026"},
            ),
            card(
                "g2",
                "Gifts (Act)",
                "Jan Doe",
                {"Nature": "A lamp", "Source": "A City", "Circumstance": "A visit"},
            ),
        ],
        "forfeited-gifts-act-feit": [
            card(
                "g2",
                "Forfeited Gifts (Act)",
                "Jan Doe",
                {"Nature": "A lamp", "Source": "A City", "Circumstance": "A visit"},
            ),
        ],
        "sponsored-travel-cbb6": [
            card(
                "t1",
                "Sponsored Travel",
                "Bo Roe · Member of Parliament",
                {
                    "Destination(s)": "Sampleland",
                    "Sponsor of the \u200btrip": "Example Society",
                    "Purpose": "A tour",
                    "Dates": "October 10, 2026 – October 18, 2026 (9 days)",
                },
                badge="Superseded",
                rules="Conflict of Interest Code for Members of the House of Commons",
            )
        ],
        "travel-cb35": [
            card(
                "f1",
                "Travel",
                "Cy Poe · Minister",
                {
                    "Description": "A flight<br>Date: 2026/08/30<br>Accepted from: Example Co<br>Circumstances: A visit <a>Show more</a>"
                },
            ),
        ],
        "penalty": [
            card(
                "p1",
                "Public Notice of Administrative Monetary Penalty",
                "Di Moe · Assistant",
                {"Description": "Late report.<br>Amount of the penalty<br>$1,200<br>Penalty is Paid."},
            )
        ],
        "liabilities-cbb4": [card("l1", "Liabilities", "Jan Doe · Adviser", {"Description": "Mortgage"})],
    }
    for folder, cards in pages.items():
        path = raw_dir / "ethics_registry" / folder / "001.html"
        path.parent.mkdir(parents=True)
        path.write_text("".join(cards), encoding="utf-8")
    disclosures.load_federal_ethics(con)
    found = {row["declaration_id"]: row for row in rows(con, "SELECT * FROM core.ethics_disclosures")}
    assert set(found) == {"g1", "g2", "t1", "f1", "p1"}  # private finances stay in raw
    assert con.execute("SELECT count(*) FROM raw.federal_ethics_declarations").fetchone() == (6,)
    assert (found["g1"]["counterpart"], found["g1"]["start_date"]) == ("A State", date(2026, 12, 1))
    assert (found["g1"]["forfeited"], found["g2"]["forfeited"]) == (False, True)
    assert found["g2"]["description"] == "A lamp; A visit"
    trip = found["t1"]
    assert (trip["person_name"], trip["role"], trip["rules"]) == ("Bo Roe", "Member of Parliament", "Code")
    assert (trip["counterpart"], trip["place"], trip["status"]) == (
        "Example Society",
        "Sampleland",
        "Superseded",
    )
    assert (trip["start_date"], trip["end_date"]) == (date(2026, 10, 10), date(2026, 10, 18))
    assert (found["f1"]["counterpart"], found["f1"]["start_date"]) == ("Example Co", date(2026, 8, 30))
    assert found["f1"]["description"].endswith("Circumstances: A visit")
    assert found["p1"]["value"] == 1200 and found["g1"]["value"] is None
    assert {row["disclosed_date"] for row in found.values()} == {date(2026, 12, 3)}


# --- Ontario travel, meal and hospitality expenses ---------------------------------------


def test_ontario_expense_claims(con, raw_dir, rows):
    def claim(name, title, kind, start, end, travel, hospitality):
        total = str(float(travel) + float(hospitality))
        return [name, title, kind, "Health", "A visit", start, end, "Ajax, ON", None, None, "0.0", travel, "0.0", "0.0", "0.0",
                travel, hospitality, "0.0", total, "April"]  # fmt: skip

    path = raw_dir / "ontario_expenses" / "claims" / "2025.json"
    path.parent.mkdir(parents=True)
    claims = [
        claim("DOE, JAN", "Minister", "Political staff", "2025-04-01", "2025-04-02", "100.5", "20.0"),
        claim(
            "ROE, BO", "Parliamentary Assistant", "Political staff", "2025-04-01", "2035-04-02", "10.0", "0.0"
        ),
        claim("POE, CY", "Staff to Minister", "Political staff", "2025-04-01", "2025-04-01", "0.0", "0.0"),
        claim("MOE, DI", "Deputy Minister", "Public servants", "2025-04-03", "2025-04-03", "5.0", "0.0"),
    ]
    path.write_text(json.dumps({"aaData": claims}), encoding="utf-8")
    disclosures.load_ontario_expenses(con)
    found = rows(con, "SELECT * FROM core.expenses ORDER BY amount DESC")
    assert [(r["role"], r["category"], r["amount"]) for r in found] == [
        ("minister", "travel", Decimal("100.50")),
        ("minister", "hospitality", 20),
        # Not "mpp": these are expenses of government, which members' own reports leave out.
        ("parliamentary_assistant", "travel", 10),
        ("official", "travel", 5),
    ]
    # An end ten years after the start is a typing error; the claim is dated by its start.
    assert found[2]["period_end"] == date(2025, 4, 1)
    assert con.execute("SELECT count(*), sum(total) FROM raw.ontario_expense_claims").fetchone() == (
        4,
        Decimal("135.50"),
    )


# --- Queries a page would use --------------------------------------------------------------


def fill(con):
    """A few rows in each register's table."""
    con.execute("""
        INSERT INTO core.donations (level, source, recipient_type, recipient, party, district, year, period_end, donor_class,
            amount, return_status, counted_elsewhere)
        SELECT 'federal', 'donations.elections_canada', 'party', 'Example Party', 'Example Party', NULL, 2024, DATE '2024-12-31',
            'individual', 100, 'filed', false FROM range(5)
        UNION ALL SELECT 'federal', 'donations.elections_canada', 'party', 'Example Party', 'Example Party', NULL, 2024,
            DATE '2024-12-31', 'individual', 1500, 'filed', false
        UNION ALL SELECT 'federal', 'donations.elections_canada', 'party', 'Example Party', 'Example Party', NULL, 2024,
            DATE '2024-12-31', 'small_total', 900, 'filed', false
        UNION ALL SELECT 'federal', 'donations.elections_canada', 'party', 'Example Party', 'Example Party', NULL, 2024,
            DATE '2024-12-31', 'individual', 50, 'filed', true
        UNION ALL SELECT 'federal', 'donations.elections_canada', 'riding_association', 'An Association', 'Example Party',
            'Montréal--Nord (Québec)', 2024, DATE '2024-12-31', 'individual', 10, 'filed', false FROM range(5)
    """)
    con.execute("""
        INSERT INTO core.lobbying_registrations (level, source, registration_id, client, lobbyist_type, status, start_date, changed_date)
        VALUES ('ontario', 'lobbying.ontario', 'A', 'Client', 'consultant', 'active', DATE '2024-01-01', DATE '2024-02-01'),
            ('ontario', 'lobbying.ontario', 'B', 'Client', 'in_house_corporation', 'active', NULL, DATE '2024-03-01')
    """)
    con.execute(
        "INSERT INTO core.lobbying_subjects VALUES ('ontario', 'lobbying.ontario', 'A', 'Health', 'a.html')"
    )
    con.execute(
        "INSERT INTO core.lobbying_targets VALUES ('ontario', 'lobbying.ontario', 'A', 'ministry', 'Ministry of Health', 'a.html')"
    )
    con.execute("""
        INSERT INTO core.ethics_disclosures (level, source, declaration_id, person_name, role, kind, rules, counterpart, value,
            start_date, disclosed_date)
        VALUES ('federal', 'e', '1', 'Bo Roe', 'Member of Parliament', 'sponsored_travel', 'Code', 'A Society', NULL,
                DATE '2024-05-01', DATE '2024-06-01'),
            ('federal', 'e', '2', 'Di Moe', 'Assistant', 'recusal', 'Act', NULL, NULL, NULL, DATE '2024-06-01'),
            ('federal', 'e', '3', 'Di Moe', 'Assistant', 'penalty', 'Act', NULL, 200, NULL, DATE '2024-06-01')
    """)
    con.execute("""
        INSERT INTO core.expenses (level, source, person_name, role, organization, period_start, period_end, category, amount)
        VALUES ('ontario', 'disclosures.ontario_expenses', 'DOE, JAN', 'minister', 'Health', DATE '2024-05-01', DATE '2024-05-02', 'travel', 10),
            -- A staff member published with a minister's title.
            ('ontario', 'disclosures.ontario_expenses', 'LOE, FAY', 'minister', 'Health', DATE '2024-05-01', DATE '2024-05-02', 'travel', 3),
            ('ontario', 'disclosures.ontario_expenses', 'POE, CY', 'staff', 'Health', DATE '2024-05-01', DATE '2024-05-02', 'hospitality', 5)
    """)


def test_register_queries(con, tmp_path):
    con.execute("CREATE TABLE core.organizations (level VARCHAR, organization_id VARCHAR, name VARCHAR)")
    con.execute(
        "CREATE TABLE core.organization_names (level VARCHAR, published_name VARCHAR, organization_id VARCHAR)"
    )
    con.execute("INSERT INTO core.organizations VALUES ('ontario', 'health', 'Health')")
    con.execute("INSERT INTO core.organization_names VALUES ('ontario', 'Ministry of Health', 'health')")
    con.execute("CREATE TABLE core.member_terms (level VARCHAR, person_name VARCHAR)")
    con.execute("INSERT INTO core.member_terms VALUES ('ontario', 'Janet Q. Doe')")
    fill(con)
    con.close()
    db = Database(tmp_path / "test.duckdb")

    (year,) = db.rows("donations_by_party_year", {"level": "federal"})
    assert (year["amount"], year["small_total"], year["listed"]) == (2900, 900, 6)  # without the 50 handed on
    kinds = db.rows("donations_by_recipient_type", {"level": "federal"})
    assert [(row["recipient_type"], row["amount"]) for row in kinds] == [
        ("party", 2900),
        ("riding_association", 50),
    ]
    assert len(db.rows("donations_by_donor_class", {"recipients": ["party"]})) == 2
    # One large contribution would show what one person gave.
    small, large = db.rows("donations_size_bands", {"level": "federal", "year": 2024, "fewest": 5})
    assert (small["contributions"], small["amount"], small["is_hidden"]) == (5, 500, False)
    assert (large["contributions"], large["amount"], large["is_hidden"]) == (None, None, True)
    ridings = {"level": "federal", "first": 2024, "last": 2024}
    (riding,) = db.rows("donations_by_riding", {**ridings, "fewest": 5})
    assert riding["riding_key"] == riding_key("Montréal--Nord (Québec)") == "montrealnord"
    assert db.rows("donations_by_riding", {**ridings, "fewest": 6}) == []

    (ministry,) = db.rows("lobbying_by_ministry", {"level": "ontario"})
    assert (ministry["ministry"], ministry["organization_id"], ministry["registrations"]) == (
        "Health",
        "health",
        1,
    )
    assert db.rows("lobbying_subjects", {"level": "ontario"})[0]["subject"] == "Health"
    (client,) = db.rows("lobbying_clients", {"level": "ontario", "rows": 10})
    assert (client["registrations"], client["by_consultants"]) == (2, 1)
    assert "1 of 2 registrations" in facts.lobbying_ontario_read(db)

    assert {row["kind"]: row["penalties"] for row in db.rows("ethics_by_year")}["penalty"] == 200
    assert db.rows("ethics_sponsored_travel")[0]["sponsor"] == "A Society"
    # Staff and appointees are never listed by name.
    named = db.rows("ethics_by_office_holder", {"since": date(2024, 1, 1)})
    assert {row["name"] for row in named} == {"Bo Roe"}
    period = {"first": date(2024, 4, 1), "last": date(2025, 3, 31)}
    assert [row["name"] for row in db.rows("ontario_ministers_expenses", period)] == ["Janet Q. Doe"]
    assert len(db.rows("ontario_government_expenses")) == 2


def test_every_register_loader_is_described():
    for module in (disclosures, donations, lobbying):
        for name in module.LOADERS:
            source = SOURCES[f"{module.__name__.removeprefix('ingest.')}.{name}"]
            assert source["licence"] in LICENCES and source["caveat"]
