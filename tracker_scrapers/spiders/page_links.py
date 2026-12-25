"""Sites that publish files as links on ordinary web pages.

Each site in sources.yaml gives a start page and regular expressions for:
    next:   pagination links to keep listing (optional)
    follow: links to visit one level down (optional)
    files:  file links to download
    stream: regex of files that are large (200 MB or so), to write straight to disk (optional)

Files found on a followed page are named <page>--<file>, because publishers
reuse file names: two FAO reports both link "2020-21-Spending-by-Ministry-and-
Program.xlsx" with different contents. The page name also carries the fiscal
year and quarter, which the file name often does not.

Used for the FAO Expenditure Monitor spreadsheets, the CIHI health spending
tables and Elections Canada's contribution files, among others.

Usage:
    uv run scrapy crawl page_links
    uv run scrapy crawl page_links -a only=fao_expenditure_monitor
"""

import re
from pathlib import PurePosixPath
from urllib.parse import unquote, urlparse

import scrapy

from tracker_scrapers.base import TrackerSpider


class PageLinksSpider(TrackerSpider):
    name = "page_links"

    async def start(self):
        for site in self.config["sites"]:
            if self.wanted(site["name"]):
                yield self.page_request(site["start"], site, listing=True)

    def parse_page(self, response, site, listing):
        links = {response.urljoin(href) for href in response.css("a::attr(href)").getall()}
        files = {url for url in links if re.search(site["files"], url, re.IGNORECASE)}
        page = PurePosixPath(urlparse(response.url).path).name
        for url in sorted(files):
            filename = None
            if not listing:
                filename = f"{page}--{PurePosixPath(unquote(urlparse(url).path)).name}"
            large = bool(re.search(site.get("stream", r"(?!)"), url))
            yield self.file_item(site["name"], url, filename=filename, stream=large, found_on=response.url)

        follow = set()
        if listing:
            for url in sorted(links - files):
                if site.get("follow") and re.search(site["follow"], url):
                    follow.add(url)
                    yield self.page_request(url, site, listing=False)
                elif site.get("next") and re.search(site["next"], url):
                    yield self.page_request(url, site, listing=True)
        # A page that should lead somewhere but does not is either a report
        # published without a spreadsheet or a sign that the site changed.
        if not files and not follow:
            self.logger.warning("%s: no matching file on %s", site["name"], response.url)

    def page_request(self, url, site, listing):
        return scrapy.Request(
            url,
            callback=self.parse_page,
            errback=self.page_failed,
            cb_kwargs={"site": site, "listing": listing},
        )
