"""Senate proactive disclosure: quarterly expenses and contracts (HTML tables).

There is no CSV or JSON export. The disclosure pages load each quarter's table
as an HTML fragment, and this spider saves those fragments unchanged. Links
inside a fragment look like "#?Year=2026&Quarter=3&Member=Senators"; the part
after "#?" is exactly what the page sends to fetch the next fragment.

Only the newest quarter is still updated, so earlier ones are not fetched again.

Saved as:
    summary/2026-Q3-Senators.html           one row per senator, by category
    contracts/2026-Q3.html                  Senate Administration contracts
    details/2026-Q3-Senators-Travel-235185.html   line items

Line items are about 150 requests per quarter. They are saved when "details" is
true in sources.yaml. since=<year> leaves out earlier quarters.

Usage:
    uv run scrapy crawl senate_expenses
    uv run scrapy crawl senate_expenses -a details=0 -a since=2024
"""

from urllib.parse import parse_qsl, urlencode

import scrapy

from tracker_scrapers.base import TrackerSpider


def quarter_of(params):
    return int(params["Year"]), int(params["Quarter"])


class SenateExpensesSpider(TrackerSpider):
    name = "senate_expenses"

    def __init__(self, details="", since="", **kwargs):
        super().__init__(**kwargs)
        self.details = self.option("details", details)
        self.since = int(since or self.config.get("since", 0))
        self.seen = set()
        self.newest = {}  # folder -> newest (year, quarter) listed

    async def start(self):
        for folder, view in (("summary", "Summary"), ("contracts", "Contracts")):
            if self.wanted(folder):
                # Without a quarter the service returns the latest one, whose
                # period menu lists all the others.
                yield scrapy.Request(
                    self.fragment_url(view, {}),
                    callback=self.parse_fragment,
                    errback=self.page_failed,
                    cb_kwargs={"folder": folder, "view": view},
                )

    def fragment_url(self, view, params):
        query = {"displayFor": view, "isHashRouted": "true", "Lang": "en", **params}
        return f"{self.config['fragment_url']}?{urlencode(query)}"

    def parse_fragment(self, response, folder, view):
        links = []
        for href in response.css('a[href*="#?"]::attr(href)').getall():
            page, _, query = href.partition("#?")
            params = dict(parse_qsl(query))
            if "Year" in params:
                links.append((page, params))
        # The first page read has the period menu, with every quarter in it.
        if folder not in self.newest:
            self.newest[folder] = max((quarter_of(params) for _, params in links), default=None)
        for page, params in links:
            if int(params["Year"]) < self.since:
                continue
            if "Expense" in params:
                if self.details:
                    yield from self.save("details", "Details", params)
            elif not page:
                yield from self.save(folder, view, params)

    def save(self, folder, view, params):
        """Save one fragment and, for a summary, read the links it contains."""
        name = f"{params['Year']}-Q{params['Quarter']}"
        for key in sorted(params.keys() - {"Year", "Quarter"}):
            name += f"-{params[key]}"
        if (folder, name) in self.seen:
            return
        self.seen.add((folder, name))
        url = self.fragment_url(view, params)
        yield self.file_item(
            folder,
            url,
            filename=f"{name}.html",
            title=f"Senate {folder} {name}",
            period=name[:7],
            immutable=quarter_of(params) < self.newest["summary" if folder == "details" else folder],
            **{"found_on": self.config["pages"][folder]},
        )
        # Only a quarter's own page links to the other groups (committees,
        # House officers) and to the line items.
        if folder == "summary":
            yield scrapy.Request(
                url,
                callback=self.parse_fragment,
                errback=self.page_failed,
                cb_kwargs={"folder": folder, "view": view},
            )
