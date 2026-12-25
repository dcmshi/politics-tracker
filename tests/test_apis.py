"""The official APIs: their register (apis.yaml), spiders and loaders."""

import asyncio
import json

import pytest
import yaml
from scrapy.http import TextResponse
from scrapy.utils.test import get_crawler

from ingest import apis, common, parliament, toronto
from tracker_scrapers.base import ROOT, load_sources
from tracker_scrapers.spiders.bank_of_canada import BankOfCanadaSpider
from tracker_scrapers.spiders.statcan import StatCanSpider, released

# --- The register -------------------------------------------------------------------

REGISTER = yaml.safe_load((ROOT / "apis.yaml").read_text(encoding="utf-8"))["apis"]
FIELDS = {
    "name",
    "government",
    "url",
    "offers",
    "format",
    "auth",
    "limits",
    "robots",
    "terms",
    "status",
    "why",
}


def datasets(section):
    """Names in a section of sources.yaml."""
    return {
        entry["name"]
        for entries in section.values()
        if isinstance(entries, list)
        for entry in entries
        if isinstance(entry, dict)
    }


@pytest.mark.parametrize("api", REGISTER, ids=lambda api: api["name"])
def test_register_is_complete_and_points_at_real_sources(api):
    assert set(api) - {"backs"} == FIELDS
    assert api["government"] in ("federal", "ontario", "toronto")
    assert api["status"] in ("used", "later", "blocked", "unused")
    assert bool(api.get("backs")) or api["status"] != "used"
    sources = load_sources()
    for reference in api.get("backs", []):
        spider, _, name = reference.partition("/")
        assert spider in sources
        assert not name or name in datasets(sources[spider]), reference


def test_register_names_each_api_once():
    names = [api["name"] for api in REGISTER]
    assert len(names) == len(set(names))


# --- Statistics Canada ----------------------------------------------------------------


def test_a_correction_after_the_release_counts_as_a_change():
    cube = {"releaseTime": "2026-11-30T08:30", "correction": [{"correctionDate": "2019-07-29"}]}
    assert released(cube) == "2026-11-30T13:30:00+00:00"  # Eastern time as UTC
    cube["correction"].append({"correctionDate": "2026-12-02"})
    assert released(cube) == "2026-12-02T05:00:00+00:00"


@pytest.fixture
def statcan(tmp_path):
    crawler = get_crawler(StatCanSpider, {"FILES_STORE": str(tmp_path)})
    spider = StatCanSpider.from_crawler(crawler)
    spider.config = {"tables": [{"name": "prices", "id": 11}, {"name": "people", "id": 22}]}
    return spider


def requests_of(spider):
    async def collect():
        return [request async for request in spider.start()]

    return asyncio.run(collect())


def answer(*cubes):
    body = [{"status": "SUCCESS", "object": {"productId": str(i), "releaseTime": t}} for i, t in cubes]
    return TextResponse("https://example.org", body=json.dumps(body).encode())


def test_statcan_asks_only_for_tables_released_since(statcan, tmp_path):
    (metadata,) = requests_of(statcan)
    assert json.loads(metadata.body) == [{"productId": 11}, {"productId": 22}]

    stamp = "2026-12-14T13:30:00+00:00"
    record = tmp_path / "_state" / "statcan" / "prices" / "11-eng.zip.json"
    record.parent.mkdir(parents=True)
    record.write_text(json.dumps({"url": "https://example.org/11-eng.zip", "stamp": stamp}))
    response = answer((11, "2026-12-14T08:30"), (22, "2026-12-14T08:30"))
    known, unknown = statcan.parse_metadata(response, **metadata.cb_kwargs)
    # The item goes to the pipeline, which leaves a file with this stamp alone.
    assert (known["url"], known["last_modified"]) == ("https://example.org/11-eng.zip", stamp)
    assert unknown.url.endswith("/getFullTableDownloadCSV/22/en")

    link = {"status": "SUCCESS", "object": "https://example.org/22-eng.zip"}
    response = TextResponse("https://example.org", body=json.dumps(link).encode())
    (item,) = statcan.parse_link(response, **unknown.cb_kwargs)
    assert (item["subdir"], item["last_modified"]) == ("people", stamp)

    newer = answer((11, "2027-01-19T08:30"), (22, "2026-12-14T08:30"))
    assert "/11/" in next(statcan.parse_metadata(newer, **metadata.cb_kwargs)).url


def test_statcan_counts_a_table_without_an_answer(statcan):
    tables = {"11": {"name": "prices", "id": 11}}
    assert list(statcan.parse_metadata(answer(), tables)) == []
    assert statcan.crawler.stats.get_value("pages_failed") == 1


# --- Bank of Canada -------------------------------------------------------------------


def test_bank_of_canada_asks_for_a_group_at_once():
    spider = BankOfCanadaSpider()
    (item,) = requests_of(spider)
    codes = spider.config["groups"][0]["series"].values()
    assert item["url"].endswith(f"/observations/{','.join(codes)}/json")
    assert item["filename"] == "interest_rates.json"


def test_interest_rates(con, raw_dir):
    path = raw_dir / "bank_of_canada" / "interest_rates" / "interest_rates.json"
    path.parent.mkdir(parents=True)
    code = load_sources()["bank_of_canada"]["groups"][0]["series"]["policy_rate"]
    observations = [
        {"d": "2026-10-01", code: {"v": "2.50"}, "UNKNOWN": {"v": "9"}},
        {"d": "2026-11-01", code: {"v": ""}},
    ]
    path.write_text(json.dumps({"observations": observations}))
    apis.load_interest_rates(con)
    query = "SELECT series, geography, period_date::VARCHAR, value, source FROM core.reference_series"
    # A month without a value is left out, not zero.
    assert con.execute(query).fetchall() == [
        ("policy_rate", "Canada", "2026-10-01", 2.5, "apis.interest_rates")
    ]


# --- Federal bills --------------------------------------------------------------------


def bill(key, session, number, **fields):
    empty = {"PassedHouseFirstReadingDateTime": None, "PassedSenateFirstReadingDateTime": None}
    return (
        {"Id": key, "ParliamentNumber": 43, "SessionNumber": session, "NumberCode": number} | empty | fields
    )


def test_bill_details_give_sponsors_and_follow_a_carried_over_bill(con, raw_dir):
    bills = [
        bill(
            1, 1, "C-210", PassedHouseFirstReadingDateTime="2020-02-03T23:30:00-05:00", SponsorPersonName=" "
        ),
        bill(2, 2, "C-210", ReinstatedFromBillDocumentId=1, SponsorPersonName="Ann Example"),
    ]
    for entry in bills:
        path = raw_dir / "parliament" / "bill_details" / f"43-{entry['SessionNumber']}" / "bill.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps([entry]))
    apis.load_bill_details(con)
    query = """SELECT bill_id, sponsor, introduced_date::VARCHAR, carried_over_from
               FROM raw.legisinfo_bill_details ORDER BY bill_id"""
    assert con.execute(query).fetchall() == [
        ("43-1/C-210", None, "2020-02-03", None),
        ("43-2/C-210", "Ann Example", "2020-02-03", "43-1/C-210"),
    ]


def test_bills_take_ottawa_days_and_sponsors(con, raw_dir):
    """The lists write Ottawa clock time as if it were UTC: midnight looks like the evening before."""
    names = (
        "LongTitleEn",
        "ShortTitleEn",
        "StatusNameEn",
        "BillDocumentTypeNameEn",
        *parliament.BILL_STAGE_DATES,
    )
    listed = [
        dict.fromkeys(names) | entry
        for entry in (
            bill(1, 1, "S-2", PassedSenateFirstReadingDateTime="2020-02-03T19:00:00-05:00")
            | {"PassedHouseFirstReadingDateTime": "2020-06-15T06:15:55.557-04:00", "SponsorPersonName": None},
            bill(2, 2, "S-2") | {"SponsorPersonName": None},
        )
    ]
    path = raw_dir / "parliament" / "bills" / "43.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(listed))
    query = """SELECT bill_id, sponsor, introduced_date::VARCHAR, latest_date::VARCHAR FROM core.bills ORDER BY bill_id"""

    parliament.load_bills(con)  # without the files of single bills
    assert con.execute(query).fetchall() == [
        ("43-1/S-2", None, "2020-02-04", "2020-06-15"),
        ("43-2/S-2", None, None, None),
    ]
    con.execute(
        "CREATE TABLE raw.legisinfo_bill_details AS SELECT * FROM (VALUES ('43-1/S-2', 'Ann Example', DATE '2020-02-04'), "
        "('43-2/S-2', 'Ann Example', DATE '2020-02-04')) AS t(bill_id, sponsor, introduced_date)"
    )
    single = raw_dir / "parliament" / "bill_details" / "43-1" / "bill.json"
    single.parent.mkdir(parents=True)
    single.write_text("[]")
    parliament.load_bills(con)
    assert con.execute(query).fetchall() == [
        ("43-1/S-2", "Ann Example", "2020-02-04", "2020-06-15"),
        # Brought back in the next session: the day is that of its first introduction.
        ("43-2/S-2", "Ann Example", "2020-02-04", None),
    ]
    assert ("parliament", "bill_details") in common.inputs_read


def test_bills_run_again_when_the_single_bills_were_not_read_yet(con, raw_dir):
    for folder in ("bills", "bill_details/43-1"):
        path = raw_dir / "parliament" / folder / "43.json"
        path.parent.mkdir(parents=True)
        path.write_text("[]")
    common.inputs_read.clear()
    parliament.load_bills(con)
    assert not common.inputs_read  # so the runner never takes it for current


# --- Toronto council meetings -----------------------------------------------------------

SCHEDULE_OLD = """_id,Term,Committee,MTGNum,Date
1,2010-2014,City Council,1,2011-01-10
2,2010-2014,City Council,2,2011-02-07
3,2010-2014,City Council,2,2011-02-08
4,2010-2014,Executive Committee,1,2011-01-20
"""
SCHEDULE_NEW = """_id,Term,Committee,MTG #,Date
1,2026-2030,City Council,1,2026-11-19
"""
VOTES = """_id,Term,Committee,Agenda Item #
1,2010-2014,City Council,2011.MM2.1
2,2010-2014,City Council,2011.EX1.4
3,2010-2014,Executive Committee,2011.EX1.4
4,2010-2014,City Council,2011.ZZ1.1
5,2026-2030,City Council,2027.CC1.2
"""
INTERESTS = """_id,Term,First Name,Last Name,Committee,Item,Item Title,Verbal Declaration Date,Verbal Declaration,Receive Date
1,2010-2014,Ann,Example,Executive Committee,2011.EX1.4,Grants,2011-01-20,a reason,
"""


def test_toronto_items_are_dated_by_their_meeting(con, raw_dir):
    for folder, name, body in (
        ("council_meeting_schedule", "2010.csv", SCHEDULE_OLD),
        ("council_meeting_schedule", "2026.csv", SCHEDULE_NEW),
        ("council_voting_record", "votes.csv", VOTES),
        ("council_declared_interests", "interests.csv", INTERESTS),
    ):
        path = raw_dir / "toronto_open_data" / folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body)
    apis.load_toronto_meetings(con)
    query = """SELECT body, agenda_item, basis, first_day::VARCHAR, last_day::VARCHAR
               FROM raw.toronto_item_meetings ORDER BY ALL"""
    assert con.execute(query).fetchall() == [
        # Decided by the committee on January 20, so not at the council meeting of January 10.
        ("City Council", "2011.EX1.4", "next_council_meeting", "2011-02-07", "2011-02-08"),
        ("City Council", "2011.MM2.1", "meeting", "2011-02-07", "2011-02-08"),
        ("City Council", "2027.CC1.2", "meeting", "2026-11-19", "2026-11-19"),
        ("Executive Committee", "2011.EX1.4", "meeting", "2011-01-20", "2011-01-20"),
    ]  # and nothing for ZZ, a code no committee is known to use

    # The voting record dates only one of its votes. A published date wins over the meeting's.
    path = raw_dir / "toronto_open_data" / "council_voting_record" / "votes.csv"
    lines = VOTES.strip().splitlines()
    more = "First Name,Last Name,Date/Time,Agenda Item Title,Motion Type,Vote,Result,Vote Description"
    path.write_text(
        f"{lines[0]},{more}\n"
        + "".join(
            f'{line},Ann,Example,{"2027-02-08" if "2027" in line else ""},Item,Adopt Item,Yes,"Carried, 1-0",\n'
            for line in lines[1:]
        )
    )
    toronto.load_council_votes(con)
    query = """SELECT body, split_part(vote_id, '/', 2), vote_date::VARCHAR, vote_date_end::VARCHAR, likely_date::VARCHAR,
                      likely_date_end::VARCHAR, date_found_by FROM core.votes ORDER BY ALL"""
    assert con.execute(query).fetchall() == [
        ("City Council", "2011.EX1.4", None, None, "2011-02-07", "2011-02-08", "next_council_meeting"),
        ("City Council", "2011.MM2.1", "2011-02-07", "2011-02-08", None, None, "meeting"),
        ("City Council", "2011.ZZ1.1", None, None, None, None, None),
        ("City Council", "2027.CC1.2", "2027-02-08", None, None, None, None),
        ("Executive Committee", "2011.EX1.4", "2011-01-20", None, None, None, "meeting"),
    ]

    apis.load_toronto_declared_interests(con)
    query = "SELECT person_name, declared_date::VARCHAR, written_date FROM raw.toronto_declared_interests"
    assert con.execute(query).fetchall() == [("Ann Example", "2011-01-20", None)]


def test_loaders_without_files_load_nothing(con, raw_dir):
    for load in apis.LOADERS.values():
        load(con)
    assert con.execute("SELECT count(*) FROM core.load_log").fetchone() == (0,)
