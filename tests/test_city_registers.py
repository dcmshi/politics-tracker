"""Sources the browser step fetches: Toronto's lobbyist registry, election contributions and ambulances, the TTC's trips,
and two federal funds. Made-up files in, tables and the site's files out.

As in test_politics_money.py, most of it is about who may be named.
"""

import io
import json
import re
import zipfile
from datetime import date, time
from decimal import Decimal
from pathlib import Path

import pytest
from openpyxl import Workbook
from scrapy.settings import Settings

from export.config import FEWEST_CONTRIBUTIONS
from export.pages.city_politics import office_key
from ingest import accountability, donations, health, lobbying, transport
from ingest.common import connect
from ingest.toronto_offices import COUNCILLORS, MAYOR, OFFICES, office
from tracker_scrapers.base import BLOCKED, browser_datasets, load_sources
from tracker_scrapers.spiders.reports import ReportsSpider

LOADED = "INSERT INTO core.load_log (source, core_table, row_count, loaded_at) VALUES ('x', 'y', 1, TIMESTAMP '2026-12-25')"
STATIC = Path(__file__).parents[1] / "web" / "static"


def save(raw_dir, *parts):
    path = raw_dir.joinpath(*parts)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def workbook(sheets):
    """The bytes of an .xlsx with {sheet name: rows}."""
    book = Workbook()
    book.remove(book.active)
    for name, rows in sheets.items():
        sheet = book.create_sheet(name)
        for row in rows:
            sheet.append(row)
    target = io.BytesIO()
    book.save(target)
    return target.getvalue()


# --- The browser step ---------------------------------------------------------------------------

APPROVED = {
    ("canada_open_data", "lobbying_registrations"),
    ("canada_open_data", "lobbying_communications"),
    ("canada_open_data", "community_building_fund"),
    ("reports", "federal_transit_allocations"),
    *(
        ("toronto_open_data", name)
        for name in (
            "lobbyist_registry",
            "campaign_contributions",
            "ambulance_response_times",
            "paramedic_performance",
            "paramedic_incidents",
            "ttc_ridership_analysis",
        )
    ),
}


def test_the_datasets_approved_on_2026_12_25_are_opted_in():
    approved = browser_datasets(load_sources())
    assert approved >= APPROVED
    # Their terms ask for written consent, which only the publisher can give.
    assert not {spider for spider, _ in approved} & {"elections_ontario"}


def test_pages_a_spider_cannot_reach_are_listed_for_the_browser(tmp_path):
    site = {
        "name": "pages",
        "robots_blocked": True,
        "documents": [{"url": "https://example.org/a.html", "title": "A", "filename": "a.html"}],
    }
    spider = ReportsSpider()
    spider.settings = Settings({"FILES_STORE": str(tmp_path)})
    listed = spider.report_item(site, **site["documents"][0])
    assert listed["not_downloaded"] == BLOCKED
    assert not {"file_urls", "stream_url"} & set(listed)
    assert "file_urls" in spider.report_item({**site, "robots_blocked": False}, **site["documents"][0])


# --- Lobbyist registry ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("typed", "name"),
    [
        ("Economic Development &amp; Culture", "Economic Development & Culture"),
        ("City Managers Office", "City Manager's Office"),
        ("ML&S", "Municipal Licensing & Standards"),
        ("I&T Enterprise Solutions Delivery", "Technology Services"),
        ("Toronto Transit Commission (TTC)", "Toronto Transit Commission"),
        ("Deputy City Manager, Infrastructure Services", "Deputy city managers"),
        ("Financial Planning Division", "Finance and treasury divisions"),
        ("City Planning, Urban Design", "City Planning"),
        ("Example Village BIA", "Business improvement areas"),
        # A person's name in place of an office is never taken for one.
        ("Ms. Roe", None),
        ("", None),
        (None, None),
    ],
)
def test_offices_typed_by_hand_get_one_name(typed, name):
    assert office(typed) == name


def test_office_names_are_not_on_the_list_twice():
    names = [name for name, _ in OFFICES]
    assert len(names) == len(set(names))


def contact(day, kind, place="", title="", name="", method="E-mail", group="1", lobbyist=("Lob", "Byist")):
    return f"""<Communication><POH_Office>{place}</POH_Office><POH_Type>{kind}</POH_Type><POH_Position>{title}</POH_Position>
        <POH_Name>{name}</POH_Name><CommunicationMethod>{method}</CommunicationMethod><CommunicationDate>{day}</CommunicationDate>
        <CommunicationGroupId>{group}</CommunicationGroupId><LobbyistNumber>9</LobbyistNumber>
        <LobbyistFirstName>{lobbyist[0]}</LobbyistFirstName><LobbyistLastName>{lobbyist[1]}</LobbyistLastName>
        <LobbyistBusinessAddress><PostalCode>M5V 1A1</PostalCode><Phone>416-555-0100</Phone></LobbyistBusinessAddress></Communication>"""


def subject(
    number,
    contacts="",
    kind="In-house",
    client="Example Corp",
    business="Corporation",
    status="Active",
    extra="",
):
    if kind == "In-house":
        named = f"<Firms><Firm><Type>In-house</Type><Name>{client}</Name><BusinessType>{business}</BusinessType></Firm></Firms>"
    else:
        named = f"""<Beneficiaries><BENEFICIARY><Type>Client</Type><Name>{client}</Name></BENEFICIARY></Beneficiaries>
            <Firms><Firm><Type>Consultant</Type><Name>A Firm</Name></Firm></Firms>"""
    return f"""<ROW><SMXML><SM><SMNumber>{number}</SMNumber><Status>{status}</Status><Type>{kind}</Type>
        <SubjectMatter>Technology;Zoning By-law</SubjectMatter><Particulars>About a thing</Particulars>
        <InitialApprovalDate>2024-01-05</InitialApprovalDate><EffectiveDate>2025-02-01</EffectiveDate>
        <ProposedStartDate>2024-01-05</ProposedStartDate><ProposedEndDate>2026-01-05</ProposedEndDate>
        <Registrant><FirstName>Reg</FirstName><LastName>Istrant</LastName><BusinessAddress><PostalCode>M5V 1A1</PostalCode></BusinessAddress></Registrant>
        <Communications>{contacts}</Communications>{named}{extra}</SM></SMXML></ROW>"""


COUNCIL = "Member of Council"
STAFF = "Staff of Member of Council"


def registry(raw_dir, *subjects):
    path = save(raw_dir, "toronto_open_data", "lobbyist_registry", "lobbyactivity.zip")
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(
            "lobbyactivity-active.xml", f"<?xml version='1.0'?><ROWSET>{''.join(subjects)}</ROWSET>"
        )


def test_toronto_registry(con, rows, raw_dir):
    member = {"place": "Ward 5 Example", "title": "Councillor", "name": "Ann Wong"}
    registry(
        raw_dir,
        subject(
            "SM1",
            contact("2025-03-01", COUNCIL, **member)
            # The same meeting, reported by a second lobbyist; and the same member on another day.
            + contact("2025-03-01", COUNCIL, **member, method="Meeting", group="2", lobbyist=("Sec", "Ond"))
            + contact("2025-03-02", COUNCIL, **member)
            + contact("2025-03-02", COUNCIL, "Ward 6 Example", "Councillor", "Bo Minnan-Wong")
            + contact("2025-03-03", COUNCIL, "Ward 6 Example", "Councillor", "Bo Minnan-Wong")
            + contact("2025-03-04", STAFF, "Office of Councillor Wong", name="Sta Ffer")
            + contact("2025-03-04", STAFF, "Councillor Minnan-Wong", name="Oth Er")
            + contact("2025-03-04", STAFF, "Deputy Mayor's Office", name="Un Known")
            + contact("2025-03-05", "Employee of the City", "transportation services", "Manager", "Em Ployee")
            + contact("", "Employee of the City", "Ms. Roe", "Manager", "Em Ployee")
            # A lobbyist who has contacted nobody yet.
            + contact("", "", method="", group=""),
            extra="<GMTFUNDINGS><GMTFUNDING><GMTName>Government of Canada</GMTName><Program>A Fund</Program></GMTFUNDING></GMTFUNDINGS>"
            "<Meetings><Meeting><Committee>A Committee</Committee><Date>2025-04-01</Date><POHS><POH><Name>Ann Wong</Name>"
            "<Office>Ward 5 Example</Office><Title>Councillor</Title><Type>Member of Council</Type></POH></POHS></Meeting></Meetings>",
        ),
        subject("SM2", kind="Consultant", client="Someone Private", status="Closed by LRO"),
        subject("SM3", client="Reg Istrant Holdings Inc."),
        subject("SM4", client="An Association", business="Professional/ Labour Association"),
    )
    lobbying.load_toronto(con)

    registrations = rows(con, "SELECT * FROM core.lobbying_registrations ORDER BY registration_id")
    assert [(r["client"], r["client_kind"], r["lobbyist_type"], r["status"]) for r in registrations] == [
        ("Example Corp", "corporation", "in_house_corporation", "active"),
        ("Someone Private", None, "consultant", "inactive"),
        # The lobbyist's own name in the client's is marked, whatever kind of organization it says it is.
        ("Reg Istrant Holdings Inc.", "own_name", "in_house_corporation", "active"),
        ("An Association", "association", "in_house_organization", "active"),
    ]
    assert (registrations[0]["start_date"], registrations[0]["changed_date"]) == (
        date(2024, 1, 5),
        date(2025, 2, 1),
    )
    assert registrations[1]["lobbyist_firm"] == "A Firm"

    found = rows(
        con,
        """SELECT contact_date, official_kind, institution, member_name, method, reports FROM core.lobbying_communications
           ORDER BY contact_date NULLS LAST, official_kind, institution, member_name""",
    )
    assert [tuple(row.values()) for row in found] == [
        (date(2025, 3, 1), "member", COUNCILLORS, "Ann Wong", "E-mail;Meeting", 2),
        (date(2025, 3, 2), "member", COUNCILLORS, "Ann Wong", "E-mail", 1),
        (date(2025, 3, 2), "member", COUNCILLORS, "Bo Minnan-Wong", "E-mail", 1),
        (date(2025, 3, 3), "member", COUNCILLORS, "Bo Minnan-Wong", "E-mail", 1),
        (date(2025, 3, 4), "member_staff", COUNCILLORS, "Ann Wong", "E-mail", 1),
        (date(2025, 3, 4), "member_staff", COUNCILLORS, "Bo Minnan-Wong", "E-mail", 1),
        # Which councillor was deputy mayor that day is not in the file.
        (date(2025, 3, 4), "member_staff", COUNCILLORS, None, "E-mail", 1),
        (date(2025, 3, 5), "employee", "Transportation Services", None, "E-mail", 1),
        (date(2025, 4, 1), "member", COUNCILLORS, "Ann Wong", "Committee meeting", 1),
        (None, "employee", None, None, "E-mail", 1),
    ]
    ids = rows(con, "SELECT communication_id FROM core.lobbying_communications")
    assert len({row["communication_id"] for row in ids}) == len(ids)
    assert rows(con, "SELECT funder, program FROM core.lobbying_funding") == [
        {"funder": "federal", "program": "A Fund"}
    ]
    assert [
        r["subject"]
        for r in rows(
            con, "SELECT subject FROM core.lobbying_subjects WHERE registration_id = 'SM1' ORDER BY 1"
        )
    ] == [
        "Technology",
        "Zoning By-law",
    ]


def test_no_lobbyist_or_staff_name_or_address_leaves_raw(con, rows, raw_dir):
    registry(
        raw_dir,
        subject(
            "SM1", contact("2025-03-01", "Employee of the City", "Toronto Water", "Manager", "Em Ployee")
        ),
    )
    lobbying.load_toronto(con)
    core = json.dumps(
        [
            rows(con, f"SELECT * FROM core.{table}")
            for table in (
                "lobbying_registrations",
                "lobbying_communications",
                "lobbying_subjects",
                "lobbying_funding",
            )
        ],
        default=str,
    )
    assert not re.search("Istrant|Byist|Ployee", core)
    everything = json.dumps(
        [
            rows(con, f"SELECT * FROM raw.toronto_lobbyist_{t}")
            for t in ("registrations", "contacts", "organizations")
        ],
        default=str,
    )
    assert "Ployee" in everything
    assert "M5V" not in everything and "555" not in everything


def test_the_mayor_has_an_office_of_their_own(con, rows, raw_dir):
    mayor = contact("2025-01-10", COUNCIL, "Mayor", "Mayor", "Max Mayor") + contact(
        "2025-02-10", COUNCIL, "Mayor", "Mayor", "Max Mayor"
    )
    registry(
        raw_dir,
        subject(
            "SM1",
            mayor
            + contact("2025-02-01", STAFF, "Mayor's Office", group="5")
            + contact("2025-02-02", STAFF, "Max Mayor", group="6"),
        ),
    )
    lobbying.load_toronto(con)
    found = rows(con, "SELECT DISTINCT institution, member_name FROM core.lobbying_communications")
    assert found == [{"institution": MAYOR, "member_name": "Max Mayor"}]


# --- Contributions in the city election ---------------------------------------------------------------

HEADINGS = [
    "Contributor's Name",
    "Contributor's Address",
    "Contributor's Postal Code",
    "Contribution Amount",
    "Contribution Returned",
    "Contribution Description",
    "Goods and Services Description",
    "Contributor Type",
    "Relationship to Candidate",
    "Candidate's Name",
    "Office",
]


def city_archive(raw_dir, mayor_total=350.5):
    def gift(name, amount, relationship=" ", returned=None):
        return [
            name,
            " ",
            "M5V 1A1",
            amount,
            returned,
            "Monetary",
            None,
            "Individual",
            relationship,
            "Roe, Jane",
            "Mayor",
        ]

    advertisers = [
        *HEADINGS[:5],
        "Contribution Type",
        *HEADINGS[6:8],
        "Registrant Name/Organization Name",
        "Registered for:",
    ]
    path = save(
        raw_dir, "toronto_open_data", "campaign_contributions", "campaign-contributions-2018-data.zip"
    )
    books = {
        "1_Summary of Contributions by Office.xlsx": [
            ["Title"],
            [],
            ["Office", "Number", "Total"],
            ["Mayor", 2.0, mayor_total],
            ["Third Party Advertiser", 1.0, 99.5],
        ],
        "2_Mayoralty.xlsx": [
            ["Title"],
            [],
            HEADINGS,
            gift("Doe, Donor", 250.25, returned=50.0),
            gift("Roe, Jane", 100.25, "Candidate"),
        ],
        "4_Third Party.xlsx": [
            ["Title"],
            [],
            advertisers,
            [
                "Doe Inc.",
                "1 Example St",
                "M5V 1A1",
                99.5,
                None,
                "Monetary",
                None,
                "Corporation",
                "A Group",
                "Third Party Advertiser",
            ],
        ],
        "8_Nobody.xlsx": [["Title"], [], HEADINGS, ["There are no contributions over $100"]],
    }
    with zipfile.ZipFile(path, "w") as archive:
        for name, sheet in books.items():
            archive.writestr(f"data/{name}", workbook({"Open Data": sheet}))


def test_toronto_contributions(con, rows, raw_dir):
    city_archive(raw_dir)
    donations.load_toronto(con)
    found = rows(con, "SELECT * FROM core.donations ORDER BY amount DESC")
    assert [
        (r["recipient_type"], r["recipient"], r["office"], r["donor_class"], r["amount"], r["returned"])
        for r in found
    ] == [
        ("candidate", "Jane Roe", "Mayor", "individual", Decimal("250.25"), Decimal("50.00")),
        ("candidate", "Jane Roe", "Mayor", "candidate", Decimal("100.25"), None),
        ("third_party", "A Group", "Third Party Advertiser", "business", Decimal("99.50"), None),
    ]
    assert found[0]["period_end"] == date(2018, 10, 22)
    assert "Donor" not in json.dumps(found, default=str)
    raw = json.dumps(rows(con, "SELECT * FROM raw.toronto_contributions"), default=str)
    assert "Doe, Donor" in raw and "M5V" not in raw and "Example St" not in raw


def test_toronto_contributions_must_add_up_to_the_printed_total(con, raw_dir):
    city_archive(raw_dir, mayor_total=351)
    with pytest.raises(ValueError, match=r"Mayor adds up to 350\.50, not the printed 351\.00"):
        donations.load_toronto(con)


@pytest.mark.parametrize(
    ("published", "key"),
    [
        ("Mayor", "mayor"),
        ("Councillor", "councillor"),
        ("Toronto Catholic District School Board", "trustee"),
        ("Conseil scolaire Viamonde", "trustee"),
        ("Third Party Advertiser", None),
    ],
)
def test_offices_of_the_city_election(published, key):
    assert office_key(published) == key


# --- Ambulances ------------------------------------------------------------------------------------------


def test_toronto_ambulances(con, rows, raw_dir):
    heading = [
        "Patient Category",
        "Plan in Minutes",
        "Plan in Percentage",
        "Performance in Percentage",
        "Response Time Standard Year",
        "Submitted Date",
    ]
    save(raw_dir, "toronto_open_data", "ambulance_response_times", "opendata_2025.xlsx").write_bytes(
        workbook(
            {
                "Land Ambulance Services": [
                    heading,
                    ["SCA", 6, 0.75, 0.811, 2024, "2024-12-31"],
                    ["SCA", 6, 0.75, None, 2025, "Submission Pending"],
                ],
                "Land Ambulance Comm. Services": [heading, ["SCA", 2, 0.8, 0.628, 2024, "2024-12-31"]],
            }
        )
    )
    figures = ["Pre-Hospital Emergency Care Type", "Year", "Actual", "Unit of Measure"]
    wait = "Arrival to Life Threatening Calls 90% of Time"
    save(raw_dir, "toronto_open_data", "paramedic_performance", "opendata_metrics.xlsx").write_bytes(
        workbook(
            {
                "Data": [
                    figures,
                    ["Emergency Request for Service", 2025, 363381, "Number"],
                    ["Emergency Transport Records", 2025, 238037, "Number"],
                    [wait, 2024, time(0, 13, 39), "Minutes:Seconds"],
                    # Minutes and seconds typed as hours and minutes.
                    [wait, 2025, time(14, 48), "Minutes:Seconds"],
                ]
            }
        )
    )
    incidents = [
        "ID",
        "Dispatch_Time",
        "Incident_Type",
        "Priority_Number",
        "Units_Arrived_At_Scene",
        "Forward_Sortation_Area",
    ]
    for name, sheets in {
        "opendata_tps_incident_data_2017-2022.xlsx": {
            "2022": [incidents, *[[1, "x", "Medical", 1, 1, "M4L"]] * 3]
        },
        # The newer file has the year again, corrected.
        "opendata_tps_incident_data_2021-2025.xlsx": {
            "Read Me": [["text"]],
            "2022": [incidents, *[[1, "x", "Medical", 1, 1, "M4L"]] * 2, [2, "x", "-", None, 1, "M4L"]],
        },
    }.items():
        save(raw_dir, "toronto_open_data", "paramedic_incidents", name).write_bytes(workbook(sheets))
    health.load_toronto_ambulances(con)

    assert [
        (r["year"], r["stage"], r["actual_share"])
        for r in rows(con, "SELECT * FROM raw.toronto_ambulance_response ORDER BY stage, year")
    ] == [(2024, "arrival", 0.811), (2025, "arrival", None), (2024, "dispatch", 0.628)]
    assert {r["item"]: r["value"] for r in rows(con, "SELECT item, value FROM core.counts")} == {
        "Emergency calls": 363381,
        "Emergency transports": 238037,
    }
    seconds = rows(
        con,
        "SELECT value FROM core.reference_series WHERE source = 'health.toronto_ambulances' ORDER BY period_date",
    )
    assert [r["value"] for r in seconds] == [819, 888]
    assert rows(
        con,
        "SELECT incident_type, priority, incidents FROM raw.toronto_ambulance_incidents ORDER BY incidents",
    ) == [
        {"incident_type": None, "priority": None, "incidents": 1},
        {"incident_type": "Medical", "priority": 1, "incidents": 2},
    ]


def test_a_time_with_hours_minutes_and_seconds_is_refused():
    with pytest.raises(ValueError, match="not a number of minutes and seconds"):
        health.minutes_and_seconds(time(1, 2, 3))


# --- Transit --------------------------------------------------------------------------------------------------


def ridership_sheet(total=100.0):
    return [
        ["TORONTO TRANSIT COMMISSION"],
        ["", "  FARE MEDIA", 2019, " 2015 *"],
        ["WHO", "ADULT"],
        ["", "     TOKENS", 60.0, 40.0],
        ["", "     PRESTO", 30.0, "N/A"],
        ["", "  SUB-TOTAL", 90.0, 40.0],
        ["", "     GTA PASS", 10.0, 10.0],
        ["", "  SYSTEM TOTAL", 100.0, 50.0],
        ["WHERE", "BUS"],
        ["", "     BUS", 100.0, 50.0],
        ["", "  SYSTEM TOTAL", total, 50.0],
        ["WHEN", "WEEKDAY", 80.0, 40.0],
        ["", "WEEKEND/HOLIDAY", 20.0, 10.0],
        ["", "  SYSTEM TOTAL", 100.0, 50.0],
        ["", "* a note"],
    ]


def test_ttc_ridership(con, rows, raw_dir):
    path = save(raw_dir, "toronto_open_data", "ttc_ridership_analysis", "1985-2019.xlsx")
    path.write_bytes(workbook({"ACTUALS": ridership_sheet()}))
    transport.load_ttc_ridership(con)
    found = rows(
        con,
        "SELECT part, item, trips FROM raw.ttc_ridership WHERE view = 'fare' AND year = 2019 AND NOT is_total ORDER BY trips",
    )
    assert [tuple(r.values()) for r in found] == [
        (None, "GTA PASS", 10_000),
        ("ADULT", "PRESTO", 30_000),
        ("ADULT", "TOKENS", 60_000),
    ]
    # A fare that did not exist has no row, rather than none sold.
    assert not rows(con, "SELECT 1 FROM raw.ttc_ridership WHERE item = 'PRESTO' AND year = 2015")
    series = rows(con, "SELECT period_date, value FROM core.reference_series ORDER BY 1")
    assert [tuple(r.values()) for r in series] == [
        (date(2015, 12, 31), 50_000),
        (date(2019, 12, 31), 100_000),
    ]

    path.write_bytes(workbook({"ACTUALS": ridership_sheet(total=99.0)}))
    with pytest.raises(ValueError, match="do not have one total"):
        transport.load_ttc_ridership(con)


FUND_HEADINGS = (
    "Province/Territory/province/territoire (English/anglais),Province/Territory/province/territoire (French/français),"
    "Location/Lieu (English/anglais),Location/Lieu (French/français),Ultimate Recipient/Bénéficiaire final (English/anglais),"
    "Ultimate Recipient/Bénéficiaire final (French/français),Ultimate recipient Type/Type de bénéficiaire final (English/anglais),"
    "Ultimate recipient Type/Type de bénéficiaire final (French/français),2024-2025,2025-2026"
)


def fund_files(raw_dir):
    save(raw_dir, "canada_open_data", "community_building_fund", "fund.csv").write_text(
        f'{FUND_HEADINGS}\nOntario,Ontario,Toronto,Toronto,"Toronto, City of","Toronto, Ville de",City,Ville,100,"1,200"\n'
        'Quebec,Québec,Lévis,Lévis,"Lévis, City of","Lévis, Ville de",City,Ville,50,\n',
        encoding="cp1252",
    )
    grid = "<tr><th>Province/Territory</th><th>2016-2017</th><th>Budget 2016 Legacy Transfer in 2016-2017</th><th>Total incl. Top Up</th></tr>"
    folder = ("reports", "federal_transit_allocations")
    save(raw_dir, *folder, "community-building-fund-allocations.html").write_text(
        f"<main><table>{grid}<tr><td>Ontario</td><td>$782,196,446</td><td>$13,778,253</td><td>$1</td></tr>"
        "<tr><td>Total</td><td>$9</td><td>$9</td><td>$9</td></tr></table></main>",
        encoding="utf-8",
    )
    save(raw_dir, *folder, "public-transit-fund-allocations.html").write_text(
        '<head><meta name="dcterms.modified" content="2026-09-08"></head><main><table><tr><th>Recipient</th><th>Province/Territory</th>'
        "<th>10-year Allocation</th></tr><tr><td>BC Transit ( 33 transit systems )</td><td>British Columbia</td><td>$189, 201,790</td></tr>"
        "<tr><td>Toronto Transit Commission</td><td>Ontario</td><td>$1,163,639,180</td></tr></table></main>",
        encoding="utf-8",
    )


def test_federal_funds(con, rows, raw_dir):
    fund_files(raw_dir)
    transport.load_community_building_fund(con)
    transport.load_public_transit_fund(con)
    found = rows(
        con,
        "SELECT place, recipient, recipient_type, fiscal_year, amount FROM raw.community_building_fund ORDER BY place DESC, fiscal_year",
    )
    assert [tuple(r.values()) for r in found] == [
        ("Toronto", "Toronto, City of", "City", "2024-25", 100),
        ("Toronto", "Toronto, City of", "City", "2025-26", 1200),
        # Nothing published for a year is no row, not nothing given.
        ("Lévis", "Lévis, City of", "City", "2024-25", 50),
    ]
    assert rows(
        con,
        "SELECT fiscal_year, is_top_up, amount FROM raw.community_building_fund_provinces ORDER BY is_top_up",
    ) == [
        {"fiscal_year": "2016-17", "is_top_up": False, "amount": 782196446},
        {"fiscal_year": "2016-17", "is_top_up": True, "amount": 13778253},
    ]
    assert rows(con, "SELECT recipient, ten_year_amount FROM raw.public_transit_fund ORDER BY 2") == [
        {"recipient": "BC Transit (33 transit systems)", "ten_year_amount": 189201790},
        {"recipient": "Toronto Transit Commission", "ten_year_amount": 1163639180},
    ]


# --- On the site ------------------------------------------------------------------------------------------------


@pytest.fixture
def site(tmp_path, raw_dir, run_export):
    """Load made-up files into a database, add rows with SQL, and export some pages with their lists."""

    def build(names, *loaders, sql=()):
        con = connect(tmp_path / "test.duckdb")
        con.execute(accountability.TABLES)
        for load in loaders:
            load(con)
        for statement in (*sql, LOADED):
            con.execute(statement)
        con.close()
        return run_export("--only", names)[1]

    return build


def test_who_lobbies_whom(site, raw_dir):
    def many(count, year, kind, place, **more):
        return "".join(
            contact(f"{year}-05-{day + 1:02}", kind, place, group=str(day), **more) for day in range(count)
        )

    registry(
        raw_dir,
        subject(
            "SM1",
            many(6, 2025, COUNCIL, "Ward 5 Example", name="Ann Roe")
            + many(3, 2024, COUNCIL, "Ward 5 Example", name="Ann Roe")
            + many(2, 2025, STAFF, "Office of Councillor Roe", name="Sta Ffer")
            + many(4, 2025, "Employee of the City", "Toronto Water")
            + many(1, 2025, "Employee of the City", "Someone At Work")
            # A year that is not over is left out.
            + many(9, 2026, COUNCIL, "Ward 5 Example", name="Ann Roe"),
        ),
        subject(
            "SM2",
            many(5, 2025, "Employee of the City", "City Planning"),
            kind="Consultant",
            client="Pri Vate",
        ),
        subject(
            "SM3",
            many(2, 2025, "Employee of the City", "City Planning"),
            kind="Consultant",
            client="Example Corp.",
        ),
        subject(
            "SM4", many(1, 2025, "Employee of the City", "City Planning"), client="Reg Istrant Holdings Inc."
        ),
    )
    pages = site("politics_money", lobbying.load_toronto)
    page = pages["politics_money"]
    lines = {line["key"]: dict(line["points"]) for line in page["city_contacts"]["series"]}
    assert lines["members"] == {"2024-01-01": 3, "2025-01-01": 6}
    assert lines["member_staff"]["2025-01-01"] == 2 and lines["city_staff"]["2025-01-01"] == 13
    assert (
        "21 contacts" in page["city_contacts"]["headline"] and "in 2025" in page["city_contacts"]["headline"]
    )
    assert {row["label"]: row["value"] for row in page["city_contacted"]["rows"]} == {
        COUNCILLORS: 8,
        "City Planning": 8,
        "Toronto Water": 4,
    }
    # An office that is not on the list is not printed: it can hold a name.
    assert page["city_contacted"]["apart"]["value"] == 1
    assert page["city_members"]["rows"] == [
        {"member": "Ann Roe", "year": 2025, "contacts": 8, "in_person": 6, "before": 3}
    ]
    # Each contact is about both subjects of its registration, and zoning is part of planning.
    assert {row["label"]: row["value"] for row in page["city_subjects"]["rows"]} == {
        "Planning and development": 21,
        "Technology": 21,
    }
    # A consultant's client with the name of a registered corporation is no private person.
    assert [(row["label"], row["value"]) for row in page["city_clients"]["rows"]] == [("Example Corp", 15)]
    assert page["city_clients"]["apart"]["value"] == 6
    assert page["record_lists"]["city_clients"] == len(pages["politics_money/city_clients"]["rows"]) == 1
    assert not re.search("Istrant|Pri Vate|Ffer|Byist|Someone", json.dumps(pages))
    [stat] = [stat for stat in page["stats"] if stat["key"] == "city_contacts"]
    assert (stat["value"], stat["prior_value"], stat["source"]["basis"]) == (21, 3, None)


CITY_GIFT = "INSERT INTO core.donations (level, source, recipient_type, recipient, office, district, year, period_end, donor_class, amount, return_status, counted_elsewhere) "


def city_gifts(count, candidate, amount, office="Mayor", donor="individual", ward="NULL"):
    return (
        f"{CITY_GIFT} SELECT 'toronto', 'donations.toronto', 'candidate', '{candidate}', '{office}', {ward}, 2018, DATE '2018-10-22', "
        f"'{donor}', {amount}, 'filed', false FROM range({count})"
    )


def test_city_election_shows_no_thin_figure(site):
    pages = site(
        "politics_money",
        sql=[
            city_gifts(5, "Big Name", 1500),
            city_gifts(5, "Big Name", 100),
            city_gifts(5, "Big Name", 700),
            city_gifts(5, "Big Name", 300),
            city_gifts(4, "Thin One", 1234),
            city_gifts(9, "Ward Person", 50, "Councillor", ward="'Ward 3'"),
            city_gifts(5, "Ward Person", 20, "Councillor", donor="candidate", ward="'Ward 3'"),
            city_gifts(2, "Few Gifts", 4321, "Councillor", ward="'Ward 4'"),
            city_gifts(3, "School Person", 77, "Toronto District School Board"),
        ],
    )
    page = pages["politics_money"]
    assert {row["label"]: row["value"] for row in page["city_offices"]["rows"]} == {
        "Mayor": 13000 + 4936,
        "City councillor": 550 + 8642,
    }
    # Four gifts are too few for a bar of all others too.
    assert [row["label"] for row in page["city_mayor"]["rows"]] == ["Big Name"]
    # Two large gifts would show what two people gave, so councillors have no bars by size.
    assert [row["office"] for row in page["city_gift_sizes"]["rows"]] == ["Mayor"]
    listed = pages["politics_money/city_candidates"]["rows"]
    assert {row["candidate"] for row in listed} == {"Big Name", "Ward Person"}
    assert min(row["contributions"] for row in listed) >= FEWEST_CONTRIBUTIONS


RETURN = """CREATE TABLE raw.ontario_municipal_transit AS SELECT 2020 AS year, '20002' AS municipality_id, 'Toronto C' AS municipality,
    'ST' AS tier, 30000::DECIMAL(18, 2) AS trips, 90000::DECIMAL(18, 2) AS expenses, 40000::DECIMAL(18, 2) AS fares_and_fees, {}, 'f' AS source_file"""


def test_trips_since_1985_and_federal_funds(site, raw_dir):
    fund_files(raw_dir)
    save(raw_dir, "toronto_open_data", "ttc_ridership_analysis", "1985-2019.xlsx").write_bytes(
        workbook({"ACTUALS": ridership_sheet()})
    )
    columns = ", ".join(
        f"NULL::DECIMAL(18, 2) AS {name}"
        for name in transport.FIR_LINES
        if name not in ("trips", "expenses", "fares_and_fees")
    )
    pages = site(
        "transportation",
        transport.load_ttc_ridership,
        transport.load_community_building_fund,
        transport.load_public_transit_fund,
        sql=[
            RETURN.format(columns),
            """CREATE TABLE raw.fir_municipalities AS SELECT * FROM (VALUES
                (2024::SMALLINT, '1999', '10X', '4099', '01', 90.0), (2024, '1999', '10X', '4299', '01', 95.0),
                (2025, '1999', '10X', '4099', '01', 95.0)) t(year, municipality_code, schedule, line, col, amount)""",
            """CREATE TABLE raw.fir_municipality_names AS SELECT * FROM (VALUES (2024::SMALLINT, '1999', 'Toronto C'),
                (2025, '1999', 'Toronto C')) t(year, municipality_code, municipality)""",
        ],
    )
    page = pages["transportation"]
    [line] = page["ttc_long_run"]["nominal"]
    points = dict(line["points"])
    assert (points["2015-01-01"], points["2019-01-01"], points["2020-01-01"]) == (50_000, 100_000, 30_000)
    assert points["2017-01-01"] is None
    fund = {line["key"]: dict(line["points"]) for line in page["city_fund"]["nominal"]}
    assert fund == {
        "set_aside": {"2024-04-01": 100, "2025-04-01": 1200},
        "counted": {"2024-01-01": 95, "2025-01-01": 95},
    }
    assert "The returns for 2024 and 2025 give the same amount" in page["city_fund"]["sources"][1]["caveat"]
    # An allocation is counted its own way, and the City's income another.
    assert len({source["basis"]["label"] for source in page["city_fund"]["sources"]}) == 2
    assert [row["label"] for row in page["fund_cities"]["rows"]] == ["Toronto"]
    assert [row["label"] for row in page["transit_fund"]["rows"]] == [
        "Toronto Transit Commission",
        "BC Transit (33 transit systems)",
    ]
    assert (
        page["record_lists"]["community_building_fund"]
        == len(pages["transportation/community_building_fund"]["rows"])
        == 2
    )


def test_ambulances_over_the_years(site):
    pages = site(
        "health",
        sql=[
            """CREATE TABLE raw.toronto_ambulance_response AS SELECT * FROM (VALUES
                (2022, 'arrival', 'SCA', 6, 0.75, 0.83), (2023, 'arrival', 'SCA', 6, 0.75, 0.79), (2024, 'arrival', 'SCA', 6, 0.75, 0.81),
                (2024, 'dispatch', 'SCA', 2, 0.8, 0.6), (2025, 'arrival', 'SCA', 6, 0.75, NULL))
                t(year, stage, severity, target_minutes, planned_share, actual_share)""",
            """INSERT INTO core.reference_series (series, geography, period_date, value, source) SELECT 'ambulance_90th_percentile_seconds',
                'Toronto (city)', make_date(2023 + i::INTEGER, 12, 31), 810 + 39 * i, 'health.toronto_ambulances' FROM range(3) t(i)""",
            """INSERT INTO core.counts (level, source, fiscal_year, period_start, period_end, grain, item, unit, is_total, value)
                SELECT 'toronto', 'health.toronto_ambulances', '2025', make_date(2023 + i::INTEGER, 1, 1), make_date(2023 + i::INTEGER, 12, 31), 'year',
                'Emergency calls', 'cases', false, 1000 + 100 * i FROM range(3) t(i)""",
        ],
    )
    page = pages["health"]
    assert page["ambulances"]["period_label"] == "2024"  # 2025 is not handed in yet
    assert page["ambulances"]["sources"][0]["name"].startswith("City of Toronto")
    assert (
        "81% of sudden cardiac arrests in time in 2024, against 83% in 2022"
        in page["ambulance_trend"]["headline"]
    )
    assert "1,200 emergency calls in 2025, 20% more than in 2023" in page["ambulance_calls"]["headline"]
    assert page["ambulance_wait"]["nominal"][0]["points"][-1] == ["2025-01-01", 14.8]
    assert "within 14 min 48 s, against 13 min 30 s in 2023" in page["ambulance_wait"]["headline"]


# --- What is published ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "fields"),
    [
        ("city_candidates", {"candidate", "office", "ward", "amount", "contributions"}),
        ("city_clients", {"client", "year", "contacts", "before", "registrations"}),
    ],
)
def test_published_lists_of_the_city_hold_only_what_they_may(name, fields):
    path = STATIC / "data" / "politics_money" / f"{name}.json"
    if not path.exists():
        pytest.skip("exported from a database without the City's registers")
    rows = json.loads(path.read_text(encoding="utf-8"))["rows"]
    assert {key for row in rows for key in row} == fields
    assert all(row.get("contributions", FEWEST_CONTRIBUTIONS) >= FEWEST_CONTRIBUTIONS for row in rows)
