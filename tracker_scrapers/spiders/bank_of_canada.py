"""Bank of Canada interest rates, from its Valet API.

Each group in sources.yaml is one request, answered with every period
published, so the file is replaced as a whole. The Bank sends no date of last
change; the file is asked for again after a week, and kept if it is the same.

Usage:
    uv run scrapy crawl bank_of_canada
"""

from tracker_scrapers.base import TrackerSpider

CHECK_DAYS = 7


class BankOfCanadaSpider(TrackerSpider):
    name = "bank_of_canada"

    async def start(self):
        for group in self.config["groups"]:
            if self.wanted(group["name"]):
                url = self.config["observations_url"].format(codes=",".join(group["series"].values()))
                yield self.file_item(
                    group["name"], url, filename=f"{group['name']}.json", expires_days=CHECK_DAYS
                )
