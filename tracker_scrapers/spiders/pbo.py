"""Parliamentary Budget Officer publications (PDF).

The publications page is filled in by the browser from a public JSON service,
whose address the page itself gives. The spider reads that service page by
page. File addresses are random codes, so files are named by the PBO's own
publication number instead.

Usage:
    uv run scrapy crawl pbo
    uv run scrapy crawl pbo -a dry_run=1
"""

import scrapy

from tracker_scrapers.base import TrackerSpider


class PboSpider(TrackerSpider):
    name = "pbo"
    # Each entry says when it last changed, and the file pipeline fetches again
    # when that is newer than our copy, so age alone is no reason to.
    custom_settings = {"FILES_EXPIRES": 36500}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.seen = set()

    async def start(self):
        if self.wanted("publications"):
            yield self.list_request(1)

    def list_request(self, page):
        return scrapy.Request(
            self.config["publications_url"].format(page=page),
            callback=self.parse_list,
            errback=self.page_failed,
            cb_kwargs={"page": page},
        )

    def parse_list(self, response, page):
        data = response.json()
        for entry in data["data"]:
            english = ((entry.get("artifacts") or {}).get("main") or {}).get("en") or {}
            if not english.get("public"):
                self.logger.warning("No English file for %s", entry["id"])
                continue
            # A few old numbers were given to two files; tell them apart by the
            # end of the file's code.
            name = entry["id"]
            if name in self.seen:
                name += "~" + english["public"][-6:]
            self.seen.add(name)
            yield self.file_item(
                "publications",
                english["public"],
                filename=f"{name}.pdf",
                title=entry["title_en"],
                date=(entry.get("release_date") or "")[:10],
                last_modified=entry.get("updated_at"),
                report_type=entry.get("type"),
                abstract=(entry.get("metadata") or {}).get("abstract_en"),
                found_on=entry["permalinks"]["en"]["website"],
            )
        if page < data["meta"]["last_page"]:
            yield self.list_request(page + 1)
