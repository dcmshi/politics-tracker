"""Federal public registry of the Conflict of Interest and Ethics Commissioner.

What ministers, their staff, other federal office-holders and MPs declare:
gifts, travel paid by others, matters they stepped back from, assets and debts;
and the Commissioner's orders, penalties and reports. There is no file to
download. The registry's search shows 30 declarations a page, each with its
full text, and this spider saves those pages, one folder per kind.

The kinds are read from the search form, so a new one is found by itself. Pages
are asked for oldest first: new declarations then come at the end, and the
earlier pages stay as they are. The last page is always asked for again.

Usage:
    uv run scrapy crawl ethics_registry
    uv run scrapy crawl ethics_registry -a only=sponsored-travel,recusal
"""

import math
import re
from urllib.parse import urlencode

import scrapy

from tracker_scrapers.base import TrackerSpider

RESULTS = re.compile(r"([\d,]+)\s*Result\(s\)")
PER_PAGE = 30
# The menus of the search form that name kinds of document.
MENUS = {"t": "declaration", "r": "report"}


def folder_name(label, value):
    """'Gifts (Act)' -> 'gifts-act'. Two kinds have the same label, so each keeps the end of its id."""
    slug = re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")
    return f"{slug}-{value[-4:]}" if re.fullmatch(r"[0-9a-f]{32}", value) else slug


class EthicsRegistrySpider(TrackerSpider):
    name = "ethics_registry"

    async def start(self):
        yield scrapy.Request(self.config["search_url"], callback=self.parse_form, errback=self.page_failed)

    def cards_url(self, menu, value, page):
        query = {menu: value, "sort": "date", "dir": "asc", "p": page}
        return f"{self.config['search_url']}/Cards?{urlencode(query)}"

    def parse_form(self, response):
        found = False
        for menu in MENUS:
            for option in response.css(f'#filterForm select[name="{menu}"] option'):
                value, label = option.attrib.get("value"), option.css("::text").get("").strip()
                if not value:
                    continue  # "All"
                found = True
                folder = folder_name(label, value)
                # only= takes the name with or without the id.
                if self.wanted(folder) or self.wanted(folder_name(label, "")):
                    yield scrapy.Request(
                        self.cards_url(menu, value, 1),
                        callback=self.parse_first_page,
                        errback=self.page_failed,
                        cb_kwargs={"menu": menu, "value": value, "folder": folder, "label": label},
                    )
        if not found:
            self.crawler.stats.inc_value("pages_failed")
            self.logger.error("No kinds of declaration in the search form on %s", response.url)

    def parse_first_page(self, response, menu, value, folder, label):
        """The first page says how many declarations there are."""
        count = RESULTS.search(response.text)
        if not count:
            self.crawler.stats.inc_value("pages_failed")
            self.logger.error("%s: no number of results on %s", label, response.url)
            return
        total = int(count[1].replace(",", ""))
        pages = math.ceil(total / PER_PAGE)
        for page in range(1, pages + 1):
            details = {"expires_days": 0} if page == pages else {}
            yield self.file_item(
                folder,
                self.cards_url(menu, value, page),
                filename=f"{page:03d}.html",
                title=label,
                results=total,
                found_on=self.config["search_url"],
                **details,
            )
