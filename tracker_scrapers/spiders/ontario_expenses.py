"""Ontario travel, meal and hospitality expenses since 2009-10.

Claims of ministers, parliamentary assistants, their staff and senior public
servants. The page on ontario.ca shows one fiscal year at a time from one JSON
file per year, and only its script says which years there are. So this spider
reads the script, and warns if it no longer finds the years in it.

A year's file is named for the calendar year it starts in: 2025.json is 2025-26.

Usage:
    uv run scrapy crawl ontario_expenses
    uv run scrapy crawl ontario_expenses -a only=2025,2026
"""

import re

import scrapy

from tracker_scrapers.base import TrackerSpider

# let latestYear = new Date("2026-05-01").getFullYear();
LATEST = re.compile(r'latestYear\s*=\s*new Date\("(\d{4})-')
# for (let i = latestYear; i >= 2009; i--)
FIRST = re.compile(r"i\s*=\s*latestYear;\s*i\s*>=\s*(\d{4})")


class OntarioExpensesSpider(TrackerSpider):
    name = "ontario_expenses"

    async def start(self):
        yield scrapy.Request(self.config["script_url"], errback=self.page_failed)

    # Scrapy declares parse as an attribute that can be reassigned; ty wants a method to allow that too.
    def parse(self, response):  # ty: ignore[incompatible-mutable-override]
        latest, first = LATEST.search(response.text), FIRST.search(response.text)
        if not latest or not first:
            self.crawler.stats.inc_value("pages_failed")
            self.logger.error("The years are no longer where they were in %s", response.url)
            return
        for year in range(int(first[1]), int(latest[1]) + 1):
            if self.wanted(str(year)):
                yield self.file_item(
                    "claims",
                    self.config["file_url"].format(year=year),
                    filename=f"{year}.json",
                    found_on=self.config["page"],
                )
