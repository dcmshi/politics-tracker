"""Ontario's lobbyists registry, kept by the province's Integrity Commissioner.

There is no file to download. The public search lists ten registrations a page,
and a click on one shows the whole registration: who lobbies, for whom, about
what, and which ministries, agencies and members they mean to contact. The
site is an old form without addresses of its own for lists or registrations, so
each page is asked for by sending back the form on the page before it, one at a
time, as a browser does.

Saved as:
    list/active-0001.html                      ten registrations, newest change first
    registrations/CL0530-20251208035718.html   one registration in full

A registration is read again only when the list gives it a new "last amendment
date". The first run is therefore long (thousands of pages at one every few
seconds) and can be stopped and continued; later ones are short.

Options (sources.yaml, or -a for one run):
    details:   true to save each registration as well as the list
    statuses:  which registrations the search is asked for: active, inactive, any

Usage:
    uv run scrapy crawl ontario_lobbyists
    uv run scrapy crawl ontario_lobbyists -a details=0
"""

import re
from datetime import datetime

import scrapy

from tracker_scrapers.base import TrackerSpider, split_arg

STATUSES = {"active": "rdoCurrentlyActive", "inactive": "rdoInactive", "any": "rdoAnyStatus"}
TOTAL = re.compile(r"(\d+)\D*items in\D*(\d+)\D*pages")


def form_fields(response):
    """What a browser would send back from the page's form, before anything is clicked."""
    fields = {}
    for box in response.css("form input[name]"):
        kind = box.attrib.get("type", "text")
        if kind in ("submit", "button", "image"):
            continue
        if kind in ("radio", "checkbox") and "checked" not in box.attrib:
            continue
        fields[box.attrib["name"]] = box.attrib.get("value", "")
    return fields


def listed(response):
    """The registrations on a page of results: (row, registration number, ISO date of last change)."""
    rows = response.css("tr.rgRow, tr.rgAltRow")
    found = []
    for index, row in enumerate(rows):
        cells = [" ".join(cell.css("::text").getall()).strip() for cell in row.css("td")]
        changed = datetime.strptime(cells[1], "%m-%d-%Y").date().isoformat()
        found.append((index, cells[5], changed))
    return found


class OntarioLobbyistsSpider(TrackerSpider):
    name = "ontario_lobbyists"

    def __init__(self, details="", statuses="", **kwargs):
        super().__init__(**kwargs)
        self.details = self.option("details", details)
        self.statuses = split_arg(statuses) or self.config.get("statuses", ["active"])

    async def fetch(self, url, form=None):
        """One page of the form. Raises if it does not load."""
        request = scrapy.FormRequest(url, formdata=form) if form else scrapy.Request(url)
        # Each page depends on the one before, and dont_filter lets one address be asked for again.
        response = await self.crawler.engine.download_async(request.replace(dont_filter=True))
        if response.status != 200:
            raise OSError(f"HTTP {response.status} from {response.url}")
        return response

    async def click(self, page, target, argument=""):
        form = {**form_fields(page), "__EVENTTARGET": target, "__EVENTARGUMENT": argument}
        return await self.fetch(page.url, form)

    async def start(self):
        # A copy from the day of the change itself may have missed a second change that day.
        known = {
            record["path"]: record["stamp"]
            for record in self.recorded_files("registrations")
            if record["checked_at"][:10] > (record["stamp"] or "")
        }
        for status in self.statuses:
            try:
                async for item in self.read_status(status, known):
                    yield item
            except Exception as error:
                # The rest of this list cannot be reached without the page that failed.
                self.crawler.stats.inc_value("pages_failed")
                self.logger.error("Stopped reading %s registrations: %s", status, error)

    async def read_status(self, status, known):
        page = await self.fetch(self.config["search_url"])
        group = page.css('input[value="rdoCurrentlyActive"]::attr(name)').get()
        button = page.css('input[type="submit"][value="SEARCH"]::attr(name)').get()
        page = await self.fetch(page.url, {**form_fields(page), group: STATUSES[status], button: "SEARCH"})
        total = TOTAL.search(" ".join(page.css("form ::text").getall()))
        if not total:
            raise OSError("the search gave no number of registrations")
        self.logger.info("%s: %s registrations on %s pages", status, *total.groups())
        if self.dry_run:
            yield self.page_item("list", page, f"{status}-0001.html", registrations=int(total[1]))
            return
        for number in range(1, int(total[2]) + 1):
            yield self.page_item("list", page, f"{status}-{number:04d}.html", registrations=int(total[1]))
            if self.details:
                async for item in self.read_details(page, known):
                    yield item
            if number < int(total[2]):
                page = await self.click(page, page.css("input.rgPageNext::attr(name)").get())

    async def read_details(self, page, known):
        # Rows are clicked on the grid, whose name is the start of its page buttons' names.
        grid = page.css("input.rgPageNext::attr(name)").get("").split("$ctl00$ctl03")[0]
        for index, number, changed in listed(page):
            filename = f"{number}.html"
            path = f"{self.name}/registrations/{filename}"
            if known.get(path) == changed:
                continue
            try:
                detail = await self.click(page, grid, f"RowClick;{index}")
            except Exception as error:
                self.crawler.stats.inc_value("pages_failed")
                self.logger.error("Could not read registration %s: %s", number, error)
                continue
            # The site keeps the clicked registration in the session, so make sure it is the right one.
            if number not in detail.text:
                self.crawler.stats.inc_value("pages_failed")
                self.logger.error("Asked for registration %s and got another", number)
                continue
            known[path] = changed
            yield self.page_item("registrations", detail, filename, last_modified=changed)
