"""Spider callbacks, given saved pages instead of the network."""

import asyncio
import logging
from pathlib import Path

import pytest
import scrapy
from scrapy.http import HtmlResponse, TextResponse
from scrapy.settings import Settings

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
    only = CommonsExpensesSpider(only="2026-1").parse_index(response)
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


def test_parliament_checks_the_open_session_every_run_and_keeps_closed_ones():
    spider = ParliamentSpider()
    spider.config = {**spider.config, "sessions": ["9-1", "45-2", "45-10"]}

    async def collect():
        return [item async for item in spider.start()]

    for item in asyncio.run(collect()):
        if item["session"] == "45-10":  # the newest, by number and not by spelling
            assert item["expires_days"] == 0 and "immutable" not in item
        else:
            assert item["immutable"] is True


# --- Reports ------------------------------------------------------------------------


def test_reports_marks_files_of_an_immutable_site():
    spider = ReportsSpider()
    url = "https://example.org/a.pdf"
    assert spider.report_item({"name": "site", "immutable": True}, url, "A")["immutable"] is True
    assert "immutable" not in spider.report_item({"name": "other"}, url, "A")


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
