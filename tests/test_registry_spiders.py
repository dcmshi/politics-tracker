"""Spiders of the registers: donations, lobbying, ethics and Ontario expenses."""

import asyncio
import json

import pytest
from scrapy.http import FormRequest, HtmlResponse, TextResponse
from scrapy.settings import Settings
from scrapy.utils.test import get_crawler

from tracker_scrapers.base import STREAM_THRESHOLD_BYTES
from tracker_scrapers.pipelines import PageFilesPipeline
from tracker_scrapers.spiders.elections_ontario import ElectionsOntarioSpider
from tracker_scrapers.spiders.ethics_registry import EthicsRegistrySpider
from tracker_scrapers.spiders.ontario_expenses import OntarioExpensesSpider
from tracker_scrapers.spiders.ontario_lobbyists import OntarioLobbyistsSpider, listed
from tracker_scrapers.spiders.page_links import PageLinksSpider


def page(url, body, kind: type[TextResponse] = HtmlResponse):
    return kind(url, body=body.encode(), encoding="utf-8")


@pytest.fixture
def make(tmp_path):
    """A spider with a crawler, for its settings and counters."""

    def build(spider_class, **arguments):
        crawler = get_crawler(spider_class, {"FILES_STORE": str(tmp_path)})
        spider = spider_class.from_crawler(crawler, **arguments)
        return spider

    return build


def test_a_site_can_ask_for_its_files_to_be_streamed():
    site = {"name": "big", "start": "https://example.org/", "files": r"\.zip$", "stream": "/a"}
    response = page("https://example.org/", '<a href="/a.zip">A</a>')
    (item,) = PageLinksSpider().parse_page(response, site, listing=True)
    assert item["stream_url"] == "https://example.org/a.zip" and "file_urls" not in item
    # For any other file the size decides, and here there is none.
    (item,) = PageLinksSpider().parse_page(response, {**site, "stream": "/b"}, listing=True)
    assert item["file_urls"] == ["https://example.org/a.zip"]
    assert PageLinksSpider().file_item("x", "u", size=STREAM_THRESHOLD_BYTES)["stream_url"] == "u"


def test_elections_ontario_takes_the_file_of_all_years():
    listing = [
        {
            "category": "CS",
            "generatedOnDate": "2026-12-24T06:30:02.2217536",
            "files": [
                {"downloadToken": "CS-en-AllYears", "fileSizeKb": 6844, "name": "All Years"},
                {"downloadToken": "CS-en-2025", "fileSizeKb": 618, "name": "2025"},
            ],
        }
    ]
    response = page("https://example.org/api/bulk-data", json.dumps(listing), TextResponse)
    (item,) = ElectionsOntarioSpider(only="CS").parse(response)
    assert item["url"].endswith("/bulk-data/download?downloadToken=CS-en-AllYears")
    assert (item["subdir"], item["filename"]) == ("CS", "CS-en-AllYears.zip")
    assert item["last_modified"] == "2026-12-24T06:30:02"
    # Any other name, or none: held data has to be asked for by name.
    assert list(ElectionsOntarioSpider(only="RTD").parse(response)) == []
    assert list(ElectionsOntarioSpider().parse(response)) == []


def test_elections_ontario_waits_for_permission(make):
    async def requests(spider):
        return [request async for request in spider.start()]

    spider = make(ElectionsOntarioSpider)
    # Set by the owner alone, on 2026-12-25 for fetching only: what it brings is held.
    assert spider.config["permission"] is True and spider.config["held"] is True
    assert len(asyncio.run(requests(spider))) == 1
    spider.config = {**spider.config, "permission": False}
    assert asyncio.run(requests(spider)) == []


def test_ontario_expenses_reads_the_years_from_the_script(make):
    script = (
        'let latestYear = new Date("2011-05-01").getFullYear();\nfor (let i = latestYear; i >= 2009; i--) {'
    )
    spider = make(OntarioExpensesSpider)
    items = list(spider.parse(page("https://example.org/a.js", script, TextResponse)))
    assert [item["filename"] for item in items] == ["2009.json", "2010.json", "2011.json"]
    assert items[-1]["url"] == "https://files.ontario.ca/pd_annual_en/2011/fiscal.json"
    # A changed script is an error to look at, not an empty success.
    assert list(spider.parse(page("https://example.org/a.js", "nothing", TextResponse))) == []
    assert spider.crawler.stats.get_value("pages_failed") == 1


SEARCH = "https://www.ethicscanada.ca/en/public-registry"
FORM = """<form id="filterForm"><select name="t"><option value="">All</option>
<option value="3ce026911b544d109fde86acdd4bcbb2">Gifts (Act)</option></select>
<select name="r"><option value="Compliance Order">Compliance Order</option></select>
<select name="s"><option value="Active">Active</option></select></form>"""


def test_ethics_registry_finds_the_kinds_and_their_pages(make):
    spider = make(EthicsRegistrySpider)
    gifts, orders = spider.parse_form(page(SEARCH, FORM))
    assert gifts.cb_kwargs["folder"] == "gifts-act-cbb2"
    assert orders.cb_kwargs["folder"] == "compliance-order"
    assert "r=Compliance+Order&sort=date&dir=asc&p=1" in orders.url
    assert len(list(make(EthicsRegistrySpider, only="gifts-act").parse_form(page(SEARCH, FORM)))) == 1

    first = page(gifts.url, "<p>1,261 Result(s) — page 1 of 43</p>")
    items = list(spider.parse_first_page(first, **gifts.cb_kwargs))
    assert len(items) == 43
    assert (items[0]["filename"], items[-1]["filename"]) == ("001.html", "043.html")
    # Only the last page can gain declarations, so only it is asked for every time.
    assert "expires_days" not in items[0] and items[-1]["expires_days"] == 0

    assert list(spider.parse_first_page(page(gifts.url, "Oops"), **gifts.cb_kwargs)) == []
    assert spider.crawler.stats.get_value("pages_failed") == 1


# --- Ontario lobbyists: a form, one page at a time ----------------------------------

GRID = "ctl00$Body$Grid"
RESULT_ROWS = [
    ("Ann Example", "12-24-2026", "Client A", "Firm", "Consultant Lobbyist", "CL0001-1"),
    ("Bo Sample", "12-20-2026", " ", "Bo Org", "In-house Organization", "OL0002-2"),
    ("Cy Test", "12-01-2026", "Client C", "Firm", "Consultant Lobbyist", "CL0003-3"),
]


def results_page(rows, number):
    cells = "".join(f'<tr class="rgRow">{"".join(f"<td>{cell}</td>" for cell in row)}</tr>' for row in rows)
    return f"""<form><input type="hidden" name="__VIEWSTATE" value="page{number}">
    <input type="button" name="{GRID}$ctl00$ctl03$ctl01$ctl28" class="rgPageNext">
    <table>{cells}</table><strong>3</strong> items in <strong>2</strong> pages</form>"""


class FakeSite:
    """Answers the registry's form like the site, and notes what was asked."""

    def __init__(self, wrong=None):
        self.asked, self.wrong = [], wrong

    async def download_async(self, request):
        url = "https://lobbyist.example/Default.aspx"
        if not isinstance(request, FormRequest):
            body = """<form><input type="hidden" name="__VIEWSTATE" value="start">
            <input type="radio" name="status" value="rdoCurrentlyActive" checked>
            <input type="radio" name="status" value="rdoAnyStatus">
            <input type="submit" name="go" value="SEARCH"></form>"""
            return page(url, body)
        form = dict(pair.split("=") for pair in request.body.decode().split("&"))
        self.asked.append((form["__VIEWSTATE"], form.get("__EVENTARGUMENT")))
        if form["__VIEWSTATE"] == "start":
            assert (form["status"], form["go"]) == ("rdoCurrentlyActive", "SEARCH")
            return page(url, results_page(RESULT_ROWS[:2], 1))
        if form["__EVENTARGUMENT"].startswith("RowClick"):
            assert form["__EVENTTARGET"] == GRID.replace("$", "%24")
            offset = {"page1": 0, "page2": 2}[form["__VIEWSTATE"]]
            row = RESULT_ROWS[offset + int(form["__EVENTARGUMENT"].rpartition("%3B")[2])]
            return page(url, f"Registration {self.wrong or row[5]}")
        return page(url, results_page(RESULT_ROWS[2:], 2))


def lobbyists(make, site, **arguments):
    spider = make(OntarioLobbyistsSpider, **arguments)
    spider.crawler.engine = site

    async def collect():
        return [item async for item in spider.start()]

    return spider, asyncio.run(collect())


def test_lobbyists_reads_each_page_and_each_registration(make, tmp_path):
    site = FakeSite()
    _, items = lobbyists(make, site)
    assert [f"{item['subdir']}/{item['filename']}" for item in items] == [
        "list/active-0001.html",
        "registrations/CL0001-1.html",
        "registrations/OL0002-2.html",
        "list/active-0002.html",
        "registrations/CL0003-3.html",
    ]
    assert items[1]["last_modified"] == "2026-12-24"
    # The next page and the details are both asked for from the page of results itself.
    assert [state for state, _ in site.asked] == ["start", "page1", "page1", "page1", "page2"]

    # Saved, a registration that has not changed is not read again.
    pipeline = PageFilesPipeline(Settings({"FILES_STORE": str(tmp_path), "FILES_EXPIRES": 20}))
    for item in items:
        saved = pipeline.process_item(item)
        assert "content" not in saved and saved["files"][0]["status"] == "downloaded"
    assert (tmp_path / "ontario_lobbyists/registrations/CL0003-3.html").exists()
    for record in (tmp_path / "_state/ontario_lobbyists/registrations").iterdir():
        content = json.loads(record.read_text(encoding="utf-8"))
        record.write_text(json.dumps({**content, "checked_at": "2026-12-24T23:00:00+00:00"}))
    _, items = lobbyists(make, FakeSite())
    # The one that changed on the day it was read may have changed again since.
    assert [item["filename"] for item in items if item["subdir"] == "registrations"] == ["CL0001-1.html"]


def test_lobbyists_without_details_and_with_a_wrong_answer(make):
    _, items = lobbyists(make, FakeSite(), details="0")
    assert [item["subdir"] for item in items] == ["list", "list"]
    # A page about another registration is an error, never saved under this one's number.
    spider, items = lobbyists(make, FakeSite(wrong="CL9999-9"))
    assert {item["subdir"] for item in items} == {"list"}
    assert spider.crawler.stats.get_value("pages_failed") == 3


def test_lobbyist_list_rows():
    response = page("https://x.example/", results_page(RESULT_ROWS[:2], 1))
    assert listed(response) == [(0, "CL0001-1", "2026-12-24"), (1, "OL0002-2", "2026-12-20")]
