"""Statistics Canada tables, as full-table CSV downloads (zipped).

For each table in sources.yaml the Web Data Service is asked for the download
link, and the zip (data CSV plus a metadata CSV) is saved.

Usage:
    uv run scrapy crawl statcan
    uv run scrapy crawl statcan -a only=federal_monthly_operations
"""

import scrapy

from tracker_scrapers.base import TrackerSpider

LINK_URL = "https://www150.statcan.gc.ca/t1/wds/rest/getFullTableDownloadCSV/{id}/en"


class StatCanSpider(TrackerSpider):
    name = "statcan"

    async def start(self):
        for table in self.config["tables"]:
            if self.wanted(table["name"]):
                yield scrapy.Request(
                    LINK_URL.format(id=table["id"]),
                    callback=self.parse_link,
                    errback=self.link_failed,
                    cb_kwargs={"table": table},
                )

    def link_failed(self, failure):
        # Without this, an HTTP error here is only an INFO line in the log.
        table = failure.request.cb_kwargs["table"]
        self.logger.error("No download link for table %s (%s): %s",
                          table["id"], table["name"], failure.value)

    def parse_link(self, response, table):
        payload = response.json()
        if payload.get("status") != "SUCCESS":
            self.logger.error("No download link for table %s: %s", table["id"], payload)
            return
        yield self.file_item(table["name"], payload["object"], table_id=table["id"])
