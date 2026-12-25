"""Spider callbacks, given saved pages instead of the network."""

import json
import logging
from pathlib import Path

import pytest
import scrapy
from scrapy.http import HtmlResponse, TextResponse, XmlResponse
from scrapy.settings import Settings

from tracker_scrapers import base
from tracker_scrapers.base import STREAM_THRESHOLD_BYTES
from tracker_scrapers.pipelines import target_path
from tracker_scrapers.spiders.ckan import CanadaOpenDataSpider, TorontoOpenDataSpider
from tracker_scrapers.spiders.commons_expenses import CommonsExpensesSpider
from tracker_scrapers.spiders.ontario_sunshine import OntarioSunshineSpider
from tracker_scrapers.spiders.page_links import PageLinksSpider
from tracker_scrapers.spiders.parliament import ParliamentSpider
from tracker_scrapers.spiders.reports import ReportsSpider
from tracker_scrapers.spiders.senate_expenses import SenateExpensesSpider

FIXTURES = Path(__file__).with_name("fixtures")


def respond(fixture, url, kind: type[TextResponse] = HtmlResponse, prefix=b""):
    return kind(url, body=prefix + (FIXTURES / fixture).read_bytes(), encoding="utf-8")


# --- Shared item shape ----------------------------------------------------------


def test_file_item_downloads_streams_or_only_lists():
    url = "https://example.org/a.csv"
    spider = PageLinksSpider()
    small = spider.file_item("folder", url, size=STREAM_THRESHOLD_BYTES - 1, note="x")
    assert small["file_urls"] == [url] and "stream_url" not in small
    assert (small["source"], small["subdir"], small["note"]) == ("page_links", "folder", "x")
    # Portals give the size as text or a number.
    large = spider.file_item("folder", url, size=str(STREAM_THRESHOLD_BYTES))
    assert large["stream_url"] == url and "file_urls" not in large
    listed = PageLinksSpider(dry_run="1").file_item("folder", url, size=STREAM_THRESHOLD_BYTES)
    assert listed["dry_run"] is True
    assert not {"file_urls", "stream_url"} & set(listed)


def test_only_limits_the_run():
    spider = PageLinksSpider(only="a, b")
    assert [spider.wanted(name) for name in ("a", "b", "c")] == [True, True, False]
    assert PageLinksSpider().wanted("c")


@pytest.mark.parametrize(
    ("url", "filename", "expected"),
    [
        ("https://example.org/files/Table%20A.xlsx?x=1", None, "s/d/Table A.xlsx"),
        ("https://example.org/files/a.csv", "b.csv", "s/d/b.csv"),
        ("https://example.org/a", "Budget: 2024/25?.csv", "s/d/Budget_ 2024_25_.csv"),
        ("https://example.org/con.csv", None, "s/d/_con.csv"),  # reserved by Windows
        ("https://example.org/", None, "s/d/unnamed"),
    ],
)
def test_target_path(url, filename, expected):
    item = {"source": "s", "subdir": "d"}
    if filename:
        item["filename"] = filename
    assert target_path(item, url) == expected


# --- CKAN portals ---------------------------------------------------------------


def test_ckan_package_skips_french_copies_empty_links_and_other_formats(caplog):
    response = respond("ckan_package.json", "https://example.org/api", TextResponse)
    with caplog.at_level(logging.WARNING):
        items = list(CanadaOpenDataSpider().parse_package(response, {"name": "contracts"}, "contracts"))
    assert [item["url"] for item in items] == ["https://example.org/files/contracts.csv"]
    assert items[0]["last_modified"] == "2026-01-02T03:04:05"
    assert items[0]["file_urls"] == [items[0]["url"]]
    assert "contracts/Broken: it has no usable URL" in caplog.text


def test_ckan_package_prefers_the_datastore_export():
    response = respond("ckan_datastore_package.json", "https://example.org/api", TextResponse)
    items = list(TorontoOpenDataSpider().parse_package(response, {"name": "votes"}, "votes"))
    # The CSV and XLSX copies of the stored table are left out; the readme is not a copy.
    assert [item["url"] for item in items] == [
        "https://example.org/datastore/dump/11111111-bbbb",
        "https://example.org/download/readme.xlsx",
    ]
    assert items[0]["filename"] == "votes.csv"
    assert items[0]["last_modified"] == "2026-02-03T00:00:00"  # the copy's date


def test_ckan_dataset_can_ask_for_fewer_downloads():
    spider = CanadaOpenDataSpider()
    response = respond(
        "ckan_package.json", "https://open.canada.ca/data/api/3/action/package_show", TextResponse
    )
    slow, usual = (
        next(iter(spider.parse_package(response, {"name": "data", **extra}, "data")))
        for extra in ({"min_days": 7}, {})
    )
    assert slow["min_days"] == 7
    assert "min_days" not in usual


def test_ckan_formats_and_match_limit_the_files():
    response = respond("ckan_package.json", "https://example.org/api", TextResponse)
    parse = CanadaOpenDataSpider().parse_package
    assert [i["resource_name"] for i in parse(response, {"name": "x", "formats": ["PDF"]}, "x")] == ["Guide"]
    assert list(parse(response, {"name": "x", "match": "nothing like it"}, "x")) == []


# --- Ontario Sunshine List --------------------------------------------------------


def sunshine(tmp_path, **arguments):
    spider = OntarioSunshineSpider(**arguments)
    spider.settings = Settings({"FILES_STORE": str(tmp_path)})
    # The real manifest starts with a byte-order mark.
    response = respond(
        "pssdfiles.json", "https://www.ontario.ca/x/pssdfiles.json", TextResponse, b"\xef\xbb\xbf"
    )
    return [
        (item["subdir"], item["kind"], item["lang"], item["format"], item["url"])
        for item in spider.parse(response)
    ]


def test_sunshine_manifest(tmp_path):
    base = "https://www.ontario.ca/files"
    assert sunshine(tmp_path) == [
        ("2023", "Compendium", "en", "csv", f"{base}/a1/tbs-pssd-compendium-2023-en-2024-03-28.csv"),
        # No CSV addendum is listed, so the format that is listed is taken.
        ("2023", "Addendum", "en", "ods", f"{base}/b2/addendum-2023-en-2024-09-01.ods"),
        ("2024", "Compendium", "en", "csv", f"{base}/c3/tbs-pssd-compendium-2024-en-2025-03-28.csv"),
    ]


def test_sunshine_arguments(tmp_path):
    found = sunshine(tmp_path, years="2023", kinds="Compendium", langs="en,fr", formats="csv,json")
    assert [row[:4] for row in found] == [
        ("2023", "Compendium", "en", "csv"),
        ("2023", "Compendium", "en", "json"),
        ("2023", "Compendium", "fr", "csv"),
    ]


def test_sunshine_warns_about_a_superseded_file(tmp_path, caplog):
    old = tmp_path / "ontario_sunshine" / "2024" / "tbs-pssd-compendium-2024-en-2025-03-01.csv"
    old.parent.mkdir(parents=True)
    old.touch()
    sunshine(tmp_path, years="2024")
    assert f"replaces {old}; remove the old file" in caplog.text


# --- House of Commons expenses ------------------------------------------------------

COMMONS = "https://www.ourcommons.ca/proactivedisclosure/en/members"


def test_commons_index_finds_the_quarters():
    response = respond("commons_index.html", COMMONS)
    requests = list(CommonsExpensesSpider().parse_index(response))
    assert [(r.cb_kwargs["quarter"], r.url) for r in requests] == [
        ("2025-4", f"{COMMONS}/2025/4"),
        ("2026-1", f"{COMMONS}/2026/1?summaryId=0a1b2c3d-0000-0000-0000-000000000001"),
    ]
    only = CommonsExpensesSpider(only="2026-1", details="0").parse_index(response)
    assert [r.cb_kwargs["quarter"] for r in only] == ["2026-1"]


def test_commons_quarter_is_final_once_a_newer_one_is_listed():
    index = respond("commons_index.html", COMMONS)
    past = {
        r.cb_kwargs["quarter"]: r.cb_kwargs["is_past"] for r in CommonsExpensesSpider().parse_index(index)
    }
    assert past == {"2025-4": True, "2026-1": False}
    page = respond("commons_quarter.html", f"{COMMONS}/2026/1")
    for is_past in (True, False):
        items = list(CommonsExpensesSpider(details="1").parse_quarter(page, "2026-1", is_past))
        assert [item["immutable"] for item in items] == [is_past, is_past]


def test_commons_quarter_page():
    report = "0a1b2c3d-0000-0000-0000-000000000001"
    member = "aaaaaaaa-0000-0000-0000-000000000002"
    response = respond("commons_quarter.html", f"{COMMONS}/2026/1")
    summary, travel = CommonsExpensesSpider(details="1").parse_quarter(response, "2026-1")
    assert summary["url"] == f"{COMMONS}/{report}/csv"
    assert (summary["filename"], summary["period"]) == (
        "members-summary-2026-1.csv",
        "April 1, 2025 - June 30, 2025",
    )
    assert travel["url"] == f"{COMMONS}/travel/{report}/{member}/csv"
    assert travel["subdir"] == "travel/2026-1"


def test_commons_quarter_page_showing_another_period_is_not_saved(caplog):
    response = respond("commons_quarter.html", f"{COMMONS}/2025/4")
    assert list(CommonsExpensesSpider().parse_quarter(response, "2025-4")) == []
    assert "shows another period" in caplog.text


# --- Senate expenses ----------------------------------------------------------------


def test_senate_quarter_is_final_once_a_newer_one_is_listed():
    menu = "".join(
        f'<a href="#?Year={year}&amp;Quarter={quarter}&amp;Member=Senators">Q</a>'
        for year, quarter in ((2025, 4), (2026, 1), (2026, 2))
    )
    line_items = '<a href="/en/details/#?Year=2025&amp;Quarter=4&amp;Expense=Travel&amp;Id=1">T</a>'
    response = HtmlResponse("https://example.org", body=(menu + line_items).encode(), encoding="utf-8")
    results = SenateExpensesSpider(details="1").parse_fragment(response, "summary", "Summary")
    found = {r["filename"]: r["immutable"] for r in results if isinstance(r, dict)}
    assert found == {
        "2025-Q4-Senators.html": True,
        "2026-Q1-Senators.html": True,
        "2026-Q2-Senators.html": False,
        "2025-Q4-Travel-1.html": True,
    }


# --- Parliament ---------------------------------------------------------------------


def legisinfo(*sessions):
    """The LEGISinfo page, as far as its session menu goes."""
    menu = "".join(f'<a data-value="{name}" data-input="parlsession">{name}</a>' for name in sessions)
    return HtmlResponse("https://example.org", body=f'{menu}<a data-value="1">x</a>'.encode())


def test_parliament_takes_the_sessions_from_the_menu():
    spider = ParliamentSpider(ballots="0", bill_details="0")
    spider.config = {**spider.config, "first_session": "9-1"}
    items = list(spider.parse_sessions(legisinfo("45-10", "45-2", "9-1", "8-3")))
    assert [item["session"] for item in items if item["subdir"] == "bills"] == ["9-1", "45-2", "45-10"]
    for item in items:
        if item["session"] == "45-10":  # the newest, by number and not by spelling
            assert item["expires_days"] == 0 and "immutable" not in item
        else:
            assert item["immutable"] is True


def test_parliament_reports_a_page_without_sessions(caplog):
    assert list(ParliamentSpider().parse_sessions(legisinfo())) == []
    assert "No sessions listed" in caplog.text


def test_parliament_ballots_follow_the_setting():
    def vote_lists_read(spider):
        found = spider.parse_sessions(legisinfo("44-1", "45-1"))
        return [request.cb_kwargs["session"] for request in found if isinstance(request, scrapy.Request)]

    assert vote_lists_read(ParliamentSpider(only="votes")) == ["44-1", "45-1"]  # on in sources.yaml
    assert vote_lists_read(ParliamentSpider(only="votes", ballots="0")) == []
    assert vote_lists_read(ParliamentSpider(only="45-1", bill_details="0")) == ["45-1"]


def test_parliament_takes_each_bill_of_a_list():
    spider = ParliamentSpider(only="bills")
    requests = [r for r in spider.parse_sessions(legisinfo("44-1", "45-1")) if isinstance(r, scrapy.Request)]
    assert [r.cb_kwargs for r in requests] == [
        {"session": "44-1", "finished": True},
        {"session": "45-1", "finished": False},
    ]
    bills = [
        {
            "NumberCode": "C-2",
            "PassedHouseFirstReadingDateTime": "2025-06-03T10:00:00",
            "PassedHouseSecondReadingDateTime": "2025-09-01T10:00:00",
            "LatestBillEventDateTime": "2026-01-01T00:00:00",  # not a stage
        },
        {"NumberCode": "S-1", "PassedHouseFirstReadingDateTime": None},
    ]
    response = TextResponse("https://example.org", body=json.dumps(bills).encode())
    passed, new = spider.parse_bills(response, **requests[1].cb_kwargs)
    assert passed["url"] == "https://www.parl.ca/legisinfo/en/bill/45-1/c-2/json"
    assert (passed["subdir"], passed["filename"]) == ("bill_details/45-1", "bill-45-1-C-2.json")
    # Fetched again once it passes another stage; in a finished session, never.
    assert passed["last_modified"] == "2025-09-01T10:00:00" and not passed["immutable"]
    assert new["last_modified"] is None
    assert all(item["immutable"] for item in spider.parse_bills(response, "44-1", True))


# --- Settings -----------------------------------------------------------------------


def test_a_normal_pull_leaves_nothing_out():
    # pipeline.py passes no arguments, so these must be on in sources.yaml.
    assert ParliamentSpider().ballots and ParliamentSpider().bill_details
    assert CommonsExpensesSpider().details
    assert SenateExpensesSpider().details
    assert SenateExpensesSpider().since == 0


def test_arguments_override_the_settings():
    spider = ParliamentSpider()
    spider.config = {"on": True, "off": False}
    assert spider.option("on", "") and not spider.option("off", "") and not spider.option("missing", "")
    assert not any(spider.option("on", given) for given in ("0", "false", "No"))
    assert spider.option("off", "1")
    assert SenateExpensesSpider(since="2024").since == 2024


# --- Reports ------------------------------------------------------------------------


@pytest.fixture
def reports_spider(tmp_path):
    spider = ReportsSpider()
    spider.settings = Settings({"FILES_STORE": str(tmp_path)})
    return spider


def test_reports_marks_files_of_an_immutable_site(reports_spider):
    spider = reports_spider
    url = "https://example.org/a.pdf"
    assert spider.report_item({"name": "site", "immutable": True}, url, "A")["immutable"] is True
    assert not spider.report_item({"name": "other"}, url, "A")["immutable"]


def reports_page(spider, site, body, url="https://example.org/list", level=0):
    """What the reports spider takes from a page: (files, pages to visit)."""
    response = HtmlResponse(url, body=body.encode(), encoding="utf-8")
    results = list(spider.parse_page(response, {"name": "site", **site}, level, ""))
    return (
        {r["url"]: r for r in results if isinstance(r, dict)},
        [r.url for r in results if isinstance(r, scrapy.Request)],
    )


def test_reports_reads_links_outside_main_but_not_in_menus(reports_spider):
    body = """<header><a href="/menu.pdf">m</a></header><nav><a href="/nav.pdf">n</a></nav>
        <div><a href="/above.pdf">Download</a></div>
        <main><a href="/inside.pdf">i</a><nav><a href="/contents.pdf">c</a></nav></main>
        <footer><a href="/foot.pdf">f</a></footer>"""
    files, _ = reports_page(reports_spider, {"files": r"\.pdf$"}, body)
    assert [url.rsplit("/", 1)[1] for url in files] == ["above.pdf", "inside.pdf", "contents.pdf"]


def test_reports_derives_pages_that_no_page_links(reports_spider):
    site = {
        "files": r"\.pdf$",
        "derive": [r"/(20\d\d)/$", r"/\1/autumn/contents.html"],
        "follow": r"/20\d\d/(autumn/contents\.html)?$",
    }
    _, pages = reports_page(reports_spider, site, '<a href="/2024/">2024</a><a href="/about/">About</a>')
    assert pages == ["https://example.org/2024/", "https://example.org/2024/autumn/contents.html"]


def test_reports_names_files_after_their_page_unless_told_how(reports_spider):
    body = '<a href="/2024/report.pdf">r</a>'

    def name(site):
        reports_spider.seen.clear()
        site = {"files": r"\.pdf$", **site}
        files, _ = reports_page(reports_spider, site, body, "https://example.org/audit.html", level=1)
        return files["https://example.org/2024/report.pdf"]["filename"]

    assert name({}) == "audit--report.pdf"
    assert name({"name_parts": 1}) == "report.pdf"
    assert name({"name_parts": 2}) == "2024--report.pdf"


def test_reports_keeps_the_name_a_file_was_saved_under(reports_spider, tmp_path):
    record = tmp_path / "_state" / "reports" / "site" / "first--a.pdf.json"
    record.parent.mkdir(parents=True)
    record.write_text('{"url": "http://example.org/a.pdf", "path": "reports/site/first--a.pdf"}')
    page = "https://example.org/second.html"
    files, _ = reports_page(reports_spider, {"files": r"\.pdf$"}, '<a href="/a.pdf">a</a>', page, level=1)
    assert files["https://example.org/a.pdf"]["filename"] == "first--a.pdf"


def test_reports_files_of_past_periods_are_final(reports_spider):
    site = {
        "files": r"/day-\d$",
        "follow": r"/session-\d+$",
        "period": r"/parliament-(\d+)/session-(\d+)",
        "name_parts": 3,
    }
    addresses = [f"https://example.org/parliament-{name}" for name in ("9/session-3", "10/session-1")]
    links = "".join(f'<a href="{address}">s</a>' for address in addresses)
    assert reports_page(reports_spider, site, links)[1] == addresses
    for address, final in zip(addresses, (True, False), strict=True):
        day = f"{address}/day-1"
        files, _ = reports_page(reports_spider, site, f'<a href="{day}">d</a>', address, level=1)
        assert files[day]["immutable"] is final


# --- Pages with file links ------------------------------------------------------------

SITE = {"name": "site", "files": r"\.xlsx$", "follow": r"/reports/", "next": r"\?page=\d+$"}


def test_page_links_listing():
    response = respond("listing_page.html", "https://example.org/reports")
    results = list(PageLinksSpider().parse_page(response, SITE, listing=True))
    items = [r for r in results if isinstance(r, dict)]
    requests = [r for r in results if isinstance(r, scrapy.Request)]
    assert [item["url"] for item in items] == ["https://example.org/files/Table%20A.xlsx"]
    assert "filename" not in items[0]
    assert {(r.url, r.cb_kwargs["listing"]) for r in requests} == {
        ("https://example.org/reports/q1-2025", False),
        ("https://example.org/reports?page=2", True),
    }


def test_page_links_followed_page_names_files_after_itself():
    response = respond("listing_page.html", "https://example.org/reports/q1-2025")
    (item,) = PageLinksSpider().parse_page(response, SITE, listing=False)
    assert item["filename"] == "q1-2025--Table A.xlsx"
    assert item["found_on"] == response.url


def test_a_sitemap_can_stand_in_for_a_list_that_a_script_fills():
    site = {
        "name": "meetings",
        "start": "https://example.org/sitemap.xml",
        "follow": r"/meetings/board/20\d\d/[^/]+$",
        "files": r"\.pdf$",
    }
    body = b"""<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
        <url><loc> https://example.org/meetings/board/2024/may-1 </loc></url>
        <url><loc>https://example.org/meetings/board/2024</loc></url></urlset>"""
    response = XmlResponse(site["start"], body=body)
    (request,) = ReportsSpider(only="meetings").parse_page(response, site, level=0, link_text="")
    assert request.url == "https://example.org/meetings/board/2024/may-1"


def test_held_data_is_fetched_only_when_named(monkeypatch):
    monkeypatch.setattr(base, "is_held", lambda spider, name: name == "held")
    assert [ReportsSpider().wanted(name) for name in ("held", "open")] == [False, True]
    assert [ReportsSpider(only="held").wanted(name) for name in ("held", "open")] == [True, False]
