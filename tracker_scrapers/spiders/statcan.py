"""Statistics Canada tables, as full-table CSV downloads (zipped).

One request to the Web Data Service gives the release time of every table in
sources.yaml. Only for a table released since the last pull is the download
link asked for and the zip (data CSV plus a metadata CSV) saved, so a run with
nothing new makes that one request.

The service answers nothing for some tables between midnight and 8:30 Eastern
time, while the day's releases are loaded; run it again later.

Usage:
    uv run scrapy crawl statcan
    uv run scrapy crawl statcan -a only=federal_monthly_operations
"""

from datetime import UTC, datetime, timedelta, timezone

import scrapy
from scrapy.http import JsonRequest

from tracker_scrapers.base import TrackerSpider

SERVICE = "https://www150.statcan.gc.ca/t1/wds/rest"
METADATA_URL = f"{SERVICE}/getCubeMetadata"
LINK_URL = f"{SERVICE}/getFullTableDownloadCSV/{{id}}/en"
# Standard time all year: in summer a release then looks an hour later than it was, never earlier.
EASTERN = timezone(timedelta(hours=-5))


def released(cube):
    """When a table last changed, in UTC: its newest release or, if later, correction."""
    dates = [cube["releaseTime"], *(entry["correctionDate"] for entry in cube.get("correction") or [])]
    newest = max(datetime.fromisoformat(value) for value in dates if value)
    return newest.replace(tzinfo=EASTERN).astimezone(UTC).isoformat()


class StatCanSpider(TrackerSpider):
    name = "statcan"

    async def start(self):
        tables = {str(table["id"]): table for table in self.config["tables"] if self.wanted(table["name"])}
        if tables:
            yield JsonRequest(
                METADATA_URL,
                data=[{"productId": int(product)} for product in tables],
                callback=self.parse_metadata,
                errback=self.page_failed,
                cb_kwargs={"tables": tables},
            )

    def parse_metadata(self, response, tables):
        answered = {
            str(entry["object"]["productId"]): released(entry["object"])
            for entry in response.json()
            if entry.get("status") == "SUCCESS"
        }
        for product, table in tables.items():
            stamp = answered.get(product)
            if not stamp:
                self.crawler.stats.inc_value("pages_failed")
                self.logger.error("No release time for table %s (%s)", product, table["name"])
                continue
            record = next(iter(self.recorded_files(table["name"])), None)
            if record and record["stamp"] == stamp:
                # The pipeline still downloads it if the file itself is gone.
                yield self.table_item(table, record["url"], stamp)
            else:
                yield scrapy.Request(
                    LINK_URL.format(id=product),
                    callback=self.parse_link,
                    errback=self.page_failed,
                    cb_kwargs={"table": table, "stamp": stamp},
                )

    def table_item(self, table, url, stamp):
        return self.file_item(table["name"], url, table_id=table["id"], last_modified=stamp)

    def parse_link(self, response, table, stamp):
        payload = response.json()
        if payload.get("status") != "SUCCESS":
            self.crawler.stats.inc_value("pages_failed")
            self.logger.error("No download link for table %s: %s", table["id"], payload)
            return
        yield self.table_item(table, payload["object"], stamp)
