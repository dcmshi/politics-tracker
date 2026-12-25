"""What a page says beside a figure: which day a vote was held, where money was left, which line is incomplete."""

import pytest

from export.access import setting
from export.common import Database, time_series
from export.headlines import share_range, year_on_year
from export.pages.about import holds
from export.sources import BASES, SOURCES
from export.summaries import over_time
from ingest import accountability, toronto
from ingest.common import connect

VOTE = "INSERT INTO core.votes (level, source, vote_id, body, session, vote_date, vote_date_end, likely_date, date_found_by, subject) "


@pytest.fixture
def page_with(tmp_path, run_export):
    def build(only, *statements):
        con = connect(tmp_path / "test.duckdb")
        con.execute(accountability.TABLES)
        for statement in statements:
            con.execute(statement)
        con.close()
        return run_export("--only", only)[1]

    return build


# --- Votes and bills ----------------------------------------------------------------------


def test_a_likely_date_is_never_the_date_of_a_vote(page_with):
    ids = ("published", "meeting", "likely")
    pages = page_with(
        "votes,about",
        VOTE + "SELECT 'toronto', 'toronto.council_votes', * FROM (VALUES "
        "('published', 'City Council', '2006-2010', DATE '2009-03-31', NULL, NULL, NULL, 'Budget'), "
        "('meeting', 'City Council', '2006-2010', DATE '2009-04-01', DATE '2009-04-03', NULL, 'meeting', 'Budget'), "
        "('likely', 'City Council', '2006-2010', NULL, NULL, DATE '2009-05-01', 'next_council_meeting', 'Budget'))",
        "INSERT INTO core.money_items (level, item_id, session, title, kind) VALUES ('toronto', 'i', '2006-2010', 'Budget', 'city_budget')",
        *(
            f"INSERT INTO core.money_votes VALUES ('toronto', '{key}', 'i', 'Adopt Item', true); "
            f"INSERT INTO core.vote_ballots (level, source, vote_id, person_name, ballot) VALUES ('toronto', 's', '{key}', 'Ann Example', 'yes')"
            for key in ids
        ),
        "INSERT INTO core.load_log (source, core_table, row_count) VALUES ('toronto.council_votes', 'core.votes', 3)",
    )
    file = pages["votes/toronto"]
    votes = {vote["id"]: vote for vote in file["votes"]}
    days = ("date", "date_to", "likely_date", "likely_date_to")
    assert {key: {day: votes[key][day] for day in days if day in votes[key]} for key in ids} == {
        "published": {"date": "2009-03-31"},
        "meeting": {"date": "2009-04-01", "date_to": "2009-04-03"},
        "likely": {"date": None, "likely_date": "2009-05-01"},
    }
    # Council members have no party, though its ballots are one row under the council's own name.
    assert file["members"][0]["parties"] == []
    assert votes["published"]["parties"][0]["party"] == "City Council"
    (source,) = pages["about"]["sources"]
    assert source["caveat"].startswith("67% of votes are published without a date")
    assert "For 1 of them the item's number names the meeting" in source["caveat"]


def test_a_database_loaded_before_the_dates_were_added_still_exports(tmp_path):
    con = connect(tmp_path / "old.duckdb")
    for column in ("vote_date_end", "likely_date", "likely_date_end", "date_found_by"):
        con.execute(f"ALTER TABLE core.votes DROP COLUMN {column}")
    con.close()
    db = Database(tmp_path / "old.duckdb")
    db.setup("dated_votes")
    assert db.con.execute("SELECT likely_date, date_found_by FROM dated_votes").fetchall() == []


def test_a_bill_on_money_names_its_sponsor(page_with):
    pages = page_with(
        "votes,politicians",
        "INSERT INTO core.bills (level, source, bill_id, session, number, title, sponsor) "
        "VALUES ('federal', 'parliament.bills', '45-1/C-1', '45-1', 'C-1', 'Appropriation Act', 'Ann Example')",
        "INSERT INTO core.money_items (level, item_id, session, title, kind) VALUES "
        "('federal', '45-1/C-1', '45-1', 'Appropriation Act', 'appropriation'), ('federal', 'motion/1', '45-1', 'Motion', 'estimates')",
    )
    assert {item["id"]: item["sponsor"] for item in pages["votes/federal"]["items"]} == {
        "45-1/C-1": "Ann Example",
        "motion/1": None,
    }
    bills = pages["politicians"]["bills"]
    assert bills["rows"][0]["sponsor"] == "Ann Example"
    assert "sponsor" not in bills["sources"][0]["caveat"]


# --- Money left unspent ---------------------------------------------------------------------


def test_unspent_money_says_which_item_it_was_left_in(page_with):
    spending = (
        "INSERT INTO core.spending (level, source, fiscal_year, period_start, period_end, grain, organization, measure, amount) "
        "SELECT 'federal', 'federal.infobase_org', '2024-25', DATE '2024-04-01', DATE '2025-03-31', 'year', 'Grain', measure, amount "
        "FROM (VALUES ('authority', 119e6), ('actual', 17e6)) AS t(measure, amount)"
    )
    pages = page_with(
        "flags",
        spending,
        "INSERT INTO core.organization_names VALUES ('federal', 'Grain', 'grain', '69', 'same', NULL)",
        "INSERT INTO core.organizations VALUES ('federal', '69', 'Grain', NULL)",
        "CREATE TABLE raw.infobase_votes AS SELECT 'FY 2024-25' AS fy_ef, 'Grain' AS org_name, * FROM (VALUES "
        "('S', 'Grain Revolving Fund', 112e6, 10e6), ('1', 'Operating', 6e6, 6e6), ('5', 'Capital', 1e6, NULL), "
        "('S', 'Pensions', 0, 1e6)) AS t(vote_and_statutory, description, authorities, expenditures)",
    )
    (initiative,) = pages["flags"]["initiatives"]
    (signal,) = initiative["signals"]
    assert signal["signal"] == "unspent"
    # The items add up to what the organization left, also with one that went over.
    assert signal["amount"] == 102_000_000 == signal["years"][0]["amount"]
    assert [(case["name"], case["amount"]) for case in signal["cases"]] == [
        ("Grain Revolving Fund", 102_000_000),
        ("Capital", 1_000_000),
        ("Pensions", -1_000_000),
    ]
    assert "appears to include money built up in earlier years" in signal["cases"][0]["detail"]


# --- Lines that are incomplete, and headlines --------------------------------------------------


def grants(**options):
    from datetime import date

    years = [date(year, 4, 1) for year in range(2015, 2020)]
    city = [date(year, 1, 1) for year in range(2015, 2020)]
    return time_series(
        [
            ("federal", "Federal", "federal", dict.fromkeys(years, 5.0)),
            ("toronto", "Toronto", "toronto", dict.fromkeys(city, 5.0)),
        ],
        "year",
        "cad",
        [],
        incomplete_before=date(2018, 4, 1),
        **options,
    )


def test_only_the_incomplete_line_is_marked(schema_of):
    block = grants(incomplete_series="federal")
    assert block["incomplete_series"] == "federal"
    assert "incomplete_series" not in grants()
    text = str(over_time(block))
    assert "2017-18 (incomplete)" in text
    assert "2017 (incomplete)" not in text
    # The change from the year before is worked out for the other line all the same.
    assert year_on_year(block, "toronto", "{value} in {period}") == "$5 in 2019, about the same as in 2018"


def test_a_share_says_if_it_is_a_record_in_few_words():
    def block(*values):
        return {
            "grain": "year",
            "nominal": [
                {"key": "a", "points": [[f"{2018 + i}-04-01", value] for i, value in enumerate(values)]}
            ],
            "real_per_capita": None,
            "incomplete_before": None,
            "partial_after": None,
            "events": [],
        }

    beside = ("after a notice", 0.03)
    assert share_range(block(0.2, 0.3, 0.4), "a", "The share", beside) == (
        "The share was 40% in 2020-21, the highest since 2018-19, with another 3% after a notice"
    )
    assert share_range(block(0.2, 0.4, 0.3), "a", "The share") == "The share was 30% in 2020-21"


# --- Sources ----------------------------------------------------------------------------------


def test_no_table_name_reaches_a_reader():
    assert holds("raw.canadabuys_award_notices") == "A published table, kept as it is"
    assert holds("core.vote_ballots") == "Each member's votes"
    assert holds("core.a_new_table") == "A new table"


def test_what_a_model_read_says_so():
    read = [key for key in SOURCES if key.startswith("analysis.")]
    assert len(read) == 5
    assert {SOURCES[key]["basis"] for key in read} == {"model_read"}
    assert all(SOURCES[key]["url"].startswith(setting("REPOSITORY")) for key in read)
    words = BASES["model_read"].definition
    assert all(part in words for part in ("language model", "page", "quote", "never added to spending"))


def test_developer_contributions_keep_blank_values_unknown(con, raw_dir):
    path = raw_dir / "toronto_open_data" / "section_37" / "table.csv"
    path.parent.mkdir(parents=True)
    path.write_text(
        "_id,Ward,Council/OMB Date,Monetary Value,ByLaw,Location,Community Benefits\n"
        "1,11,1988-10-22T00:00:00,1360000,972-1988,2 Bloor Street East,Social housing\n"
        "2,None,None,None,1-2000,Somewhere,Public art\n"
    )
    toronto.load_section_37(con)
    query = "SELECT ward, decision_date::VARCHAR, value, by_law FROM raw.toronto_section_37 ORDER BY row_id"
    assert con.execute(query).fetchall() == [
        ("University-Rosedale", "1988-10-22", 1360000, "972-1988"),
        (None, None, None, "1-2000"),
    ]
