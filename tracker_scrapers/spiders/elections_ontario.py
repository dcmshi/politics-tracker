"""Elections Ontario: political contributions since 2014, as bulk files.

The download page is filled from a short JSON list, which this spider reads.
It names two categories, and one file per year plus one of all years in each:
    CS    contributions in the audited returns that parties, constituency
          associations, candidates and contestants filed
    RTD   what parties and leadership contestants report within days of
          receiving it: money only, and not audited
Both hold many of the same contributions, so they are never added together.
Only the file of all years is taken. It is made again every night, whether or
not anything changed, so each run fetches it (about 16 MB for both).

Switched off. The terms of use of elections.on.ca forbid scripts to copy data
from its sites, and forbid republishing it without written consent, although
its robots.txt allows the address and the page offers the files to anyone. The
spider asks for nothing until sources.yaml says "permission: true", which only
the owner sets, once Elections Ontario has agreed in writing.

Usage:
    uv run scrapy crawl elections_ontario
    uv run scrapy crawl elections_ontario -a only=CS
"""

import scrapy

from tracker_scrapers.base import TrackerSpider


class ElectionsOntarioSpider(TrackerSpider):
    name = "elections_ontario"

    async def start(self):
        if not self.config.get("permission"):
            self.logger.warning("Not requested: Elections Ontario's terms of use need its consent first")
            return
        yield scrapy.Request(self.config["list_url"], errback=self.page_failed)

    # Scrapy declares parse as an attribute that can be reassigned; ty wants a method to allow that too.
    def parse(self, response):  # ty: ignore[incompatible-mutable-override]
        for category in response.json():
            name = category["category"]
            if not self.wanted(name):
                continue
            whole = [f for f in category["files"] if f["downloadToken"].endswith("-AllYears")]
            if not whole:
                self.logger.warning("%s: no file of all years is listed", name)
            for file in whole:
                token = file["downloadToken"]
                yield self.file_item(
                    name,
                    f"{self.config['list_url']}/download?downloadToken={token}",
                    filename=f"{token}.zip",
                    last_modified=category["generatedOnDate"][:19],
                    found_on=self.config["page"],
                )
