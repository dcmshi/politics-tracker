"""Who held office and what is a money bill: ingest/accountability.py on small made-up files."""

from datetime import date
from itertools import pairwise

import pytest

from export.config import GOVERNMENTS
from export.pages.governments import pandemic
from ingest import accountability as acc


@pytest.mark.parametrize(
    ("one", "other"),
    [
        ("Ministry Of The Attorney General", "Attorney General"),
        ("Premier, Office of the", "Office of the Premier"),
        ("Children?s Services", "Children\u2019s Services"),
        ("Parks, Forestry & Recreation", "Parks, Forestry and Recreation"),
        ("Ministry for Seniors and Accessibility", "Seniors And Accessibility"),
    ],
)
def test_spellings_of_one_organization_share_a_key(one, other):
    assert acc.name_key(one) == acc.name_key(other)


def test_different_organizations_keep_different_keys():
    assert acc.name_key("Health") != acc.name_key("Health and Long-Term Care")
    assert acc.name_key("Office of the Premier") != acc.name_key("Premier")


def test_riding_key_ignores_dashes_accents_and_brackets():
    names = [
        "Lac-Saint-Jean",
        "Lac--Saint-Jean",
        "LAC SAINT JEAN",
        "(24) Lac-Saint-Jean",
        "Lac—Saint-Jéan (2013)",
    ]
    assert {acc.riding_key(name) for name in names} == {"lacsaintjean"}


@pytest.mark.parametrize(
    ("title", "kind"),
    [
        (
            "An Act for granting to His Majesty certain sums of money for the federal public administration for the "
            "fiscal year ending March 31, 2024",
            "appropriation",
        ),
        ("Appropriation Act No. 4, 2023-24", "appropriation"),
        ("Supply Act, 2024", "appropriation"),
        (
            "A second Act to implement certain provisions of the budget tabled in Parliament on March 22, 2016 and other measures",
            "budget_implementation",
        ),
        (
            "An Act to implement certain provisions of the fall economic statement tabled in Parliament on November 21, 2023",
            "budget_implementation",
        ),
        ("Building Ontario For You Act (Budget Measures), 2024", "budget_implementation"),
        ("An Act respecting certain payments to be made out of the Consolidated Revenue Fund", "payment"),
        ("An Act to amend the Excise Tax Act and the Competition Act", "tax"),
        # These name a money act without being one.
        (
            "An Act to amend the Canada Labour Code (harassment and violence), the Parliamentary Employment and Staff "
            "Relations Act and the Budget Implementation Act, 2017, No. 1",
            None,
        ),
        ("Election Finances Amendment Act (Quarterly Allowances), 2024", None),
        ("Less Red Tape, More Common Sense Act, 2023", None),
    ],
)
def test_money_bills_are_picked_by_title(title, kind):
    assert acc.classify(title, acc.BILL_RULES) == kind


@pytest.mark.parametrize(
    ("kind", "title", "introduced", "expected"),
    [
        (
            "appropriation",
            "certain sums of money for the federal public administration for the fiscal year ending March 31, 2024",
            date(2023, 3, 22),
            ("2023-24", "stated"),
        ),
        ("appropriation", "Supply Act, 2024", date(2024, 3, 18), ("2023-24", "stated")),
        (
            "budget_implementation",
            "certain provisions of the budget tabled in Parliament on March 28, 2023",
            date(2023, 4, 20),
            ("2023-24", "budget date"),
        ),
        (
            "budget_implementation",
            "certain provisions of the budget tabled in Parliament on November 4, 2025",
            date(2025, 11, 18),
            ("2025-26", "budget date"),
        ),
        ("estimates", "Concurrence in Interim Supply", date(2023, 3, 22), ("2023-24", "introduced")),
        # Before April it could be this year's last estimates or next year's first.
        ("estimates", "Concurrence in estimates", date(2022, 3, 24), (None, None)),
        ("estimates", "Concurrence in estimates", date(2022, 6, 7), ("2022-23", "introduced")),
    ],
)
def test_money_measures_are_tied_to_the_year_they_fund(kind, title, introduced, expected):
    assert acc.money_year(kind, title, introduced) == expected


def test_only_votes_on_the_measure_itself_decide():
    assert acc.vote_stage("2nd reading of Bill C-15, An Act to implement") == ("second reading", True)
    assert acc.vote_stage("Third Reading of Bill 2, An Act") == ("third reading", True)
    assert acc.vote_stage("2nd reading of Bill C-15 (reasoned amendment)")[1] is False
    assert acc.vote_stage("Motion for closure on Second Reading of Bill 36")[1] is False
    assert acc.vote_stage("Time allocation for Bill C-31")[1] is False


def test_a_government_stays_until_its_successor_takes_office():
    leaders = [(date(2006, 2, 6), date(2015, 11, 3)), (date(2015, 11, 4), None)]
    elections = {
        day: day.year for day in (date(2006, 1, 23), date(2011, 5, 2), date(2015, 10, 19), date(2019, 10, 21))
    }
    assert acc.government_periods(leaders, elections) == [
        (0, date(2006, 2, 6), date(2011, 5, 1), 2006),
        (0, date(2011, 5, 2), date(2015, 11, 3), 2011),  # past the election it lost
        (1, date(2015, 11, 4), date(2019, 10, 20), 2015),
        (1, date(2019, 10, 21), None, 2019),
    ]


def test_a_member_who_changes_party_gets_two_periods():
    parties = [("Blue", date(2015, 10, 19), date(2022, 9, 12)), ("Independent", date(2022, 9, 13), None)]
    assert acc.party_periods(date(2015, 10, 19), date(2025, 4, 27), parties) == [
        ("Blue", date(2015, 10, 19), date(2022, 9, 12)),
        ("Independent", date(2022, 9, 13), date(2025, 4, 27)),
    ]


def test_the_party_joined_last_counts_when_an_old_one_was_left_open():
    parties = [("Provincial party", date(2014, 4, 7), None), ("Red", date(2020, 1, 1), None)]
    assert acc.party_periods(date(2020, 1, 1), None, parties) == [("Red", date(2020, 1, 1), None)]


MINISTER = """<OrganizationMemberForWeb><NameEn>{role}</NameEn><LastFirstName>{name}</LastFirstName>
<StartDate>{start}T04:00:00Z</StartDate><EndDate>{end}</EndDate><IsActing>false</IsActing>
<ToBeStyledAsEn>Minister of {portfolio}</ToBeStyledAsEn><PortFolioEn>{portfolio}</PortFolioEn>
<OrganizationNameEn>{organization}</OrganizationNameEn><PartyEn>Red</PartyEn></OrganizationMemberForWeb>"""


@pytest.fixture
def ministers(raw_dir):
    """ParlInfo's minister file and InfoBase's organization list, as the publishers lay them out."""
    people = [
        ("Minister", "Bay, Ann", "2015-11-04", "2019-11-19T05:00:00Z", "Transport", "Transport"),
        ("Minister", "Cole, James (Jim) K.", "2019-11-20", "", "Transport", "Transport"),
        ("Minister of State", "Dale, Eve", "2019-11-20", "", "Transport", "Transport"),
        ("Critic", "Elm, Fay", "2019-11-20", "", "Transport", "Transport"),
    ]
    folder = raw_dir / "reports" / "parlinfo"
    folder.mkdir(parents=True)
    keys = ("role", "name", "start", "end", "portfolio", "organization")
    text = "".join(MINISTER.format(**dict(zip(keys, person, strict=True))) for person in people)
    (folder / "ministers.xml").write_text(f"<Array>{text}</Array>", encoding="utf-8")

    infobase = raw_dir / "canada_open_data" / "gc_infobase"
    infobase.mkdir(parents=True)
    rows = [
        f"{year},{key},{ministry},{name},,{form}"
        for year in (2018, 2019)
        for key, ministry, name, form in (
            (138, 2, "Department of Transport", 1),
            (334, 2, "VIA Rail Canada Inc.", 2),
            (238, 2, "Office of the Auditor General", 3),
        )
    ]
    header = "year,id,ministry_id,legal_title_en,applied_title_en,insitutional_form_id"
    (infobase / "organizations.csv").write_text("\n".join([header, *rows]), encoding="utf-8")
    (infobase / "reference_values.csv").write_text(
        "type,id,name_en\nministry,2,Transport\ninstitutional_form,1,Ministerial Departments\n"
        "institutional_form,2,Crown Corporations\ninstitutional_form,3,Agents Of Parliament\n",
        encoding="utf-8",
    )


def test_ministers_are_linked_to_their_department_and_agencies(con, ministers, rows):
    con.execute("""
        CREATE TABLE raw.infobase_votes AS SELECT * FROM (VALUES
            (138, 'Department of Transport'), (334, 'VIA Rail Canada Inc.'), (238, 'Office of the Auditor General')
        ) AS t(org_id, org_name)""")
    acc.load_organizations(con)
    acc.load_ministers(con)
    found = rows(
        con,
        """SELECT o.name, m.person_name, m.link, m.start_date, m.end_date FROM core.organization_ministers m
           JOIN core.organizations o USING (level, organization_id) ORDER BY o.name, m.start_date""",
    )
    # A department and an agency in its portfolio, told apart. No minister answers for an agent of
    # Parliament, and neither a minister of state nor a critic answers for a department.
    assert [(row["name"], row["person_name"], row["link"]) for row in found] == [
        ("Department of Transport", "Ann Bay", "department"),
        ("Department of Transport", "Jim Cole", "department"),
        ("VIA Rail Canada Inc.", "Ann Bay", "portfolio"),
        ("VIA Rail Canada Inc.", "Jim Cole", "portfolio"),
    ]
    assert (found[0]["end_date"], found[1]["start_date"], found[1]["end_date"]) == (
        date(2019, 11, 19),
        date(2019, 11, 20),
        None,
    )


def test_seeds_only_name_known_things():
    """A typo in a seed would silently drop a link."""
    names = {(row["level"], acc.name_key(row["organization"])) for row in acc._seed("organizations")}
    assert ("ontario", acc.name_key("Solicitor General")) in names
    assert {row["relation"] for row in acc._seed("organizations")} == {
        "same",
        "renamed",
        "part",
        "formed_from",
    }
    assert {row["scope"] for row in acc._seed("minister_portfolios")} == {"ministry", "organization"}
    terms = acc._seed("toronto_governments")
    for before, after in pairwise(terms):
        gap = date.fromisoformat(after["start_date"]) - date.fromisoformat(before["end_date"])
        assert gap.days == 1  # no day without a row, so a vacant office is stated
    assert all(
        row["source_url"].startswith("https://") and row["date_source_url"].startswith("https://")
        for row in terms
    )


def test_loaders_without_files_write_nothing(con, raw_dir):
    for load in acc.LOADERS.values():
        load(con)
    assert con.execute("SELECT count(*) FROM core.ministers").fetchone() == (0,)
    assert con.execute("SELECT count(*) FROM core.governments WHERE level <> 'toronto'").fetchone() == (0,)
    # Toronto's mayors are a hand-checked list, so they need no download.
    assert con.execute("SELECT count(*) FROM core.governments WHERE leader = 'Rob Ford'").fetchone() == (1,)


def test_pandemic_years_follow_each_governments_fiscal_year():
    assert pandemic(GOVERNMENTS["federal"]) == {
        "label": "Pandemic years",
        "start_date": "2020-04-01",
        "end_date": "2022-03-31",
    }
    assert pandemic(GOVERNMENTS["toronto"])["end_date"] == "2021-12-31"
