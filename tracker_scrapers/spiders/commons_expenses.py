"""House of Commons members' expenses (proactive disclosure), by quarter.

Each quarter has a summary page with one row per MP (staff salaries, travel,
hospitality, contracts) and a CSV export of that table. The summary page also
lists every other quarter, so one page is enough to find them all.

Quarters are labelled <year>-<quarter> as in the site's own addresses, where
the year is the one the fiscal year ends in: 2026-1 is April to June 2025.

The list starts at 2021-2 (July 2020). Older periods are on the site's
"previous reports" page only as PDF and HTML, so they are not collected here.
Only the newest quarter is still updated, so earlier ones are not fetched again.

Each MP's line-item travel, hospitality and contract reports are saved too when
"details" is true in sources.yaml. That is roughly a thousand small files per
quarter: hours for the first run, and only the newest quarter after that.

Hospitality reports come in two layouts. Most have one Total per line; those
with an Amount column repeat the claim's Total on each supplier's line, so add
up Amount there, not Total.

Usage:
    uv run scrapy crawl commons_expenses
    uv run scrapy crawl commons_expenses -a only=2026-1 -a details=0
"""

import re

import scrapy

from tracker_scrapers.base import TrackerSpider

QUARTER_LINK = re.compile(r"/proactivedisclosure/en/members/(\d{4})/(\d)(\?summaryId=[0-9a-f-]+)?$")
SUMMARY_CSV = re.compile(r"/proactivedisclosure/en/members/([0-9a-f-]{36})/csv$")
DETAIL_LINK = re.compile(
    r"/proactivedisclosure/en/members/(travel|hospitality|contract)/\d{4}/\d/([0-9a-f-]{36})$"
)
DETAIL_CSV = "/proactivedisclosure/en/members/{kind}/{report_id}/{member_id}/csv"
QUARTER_NAMES = {"1": "first-quarter", "2": "second-quarter", "3": "third-quarter", "4": "fourth-quarter"}


class CommonsExpensesSpider(TrackerSpider):
    name = "commons_expenses"
    allowed_domains = ["www.ourcommons.ca"]

    def __init__(self, details="", **kwargs):
        super().__init__(**kwargs)
        self.details = self.option("details", details)

    async def start(self):
        yield scrapy.Request(self.config["start_url"], callback=self.parse_index, errback=self.page_failed)

    def parse_index(self, response):
        quarters = {}
        for href in response.css("a::attr(href)").getall():
            match = QUARTER_LINK.search(href)
            if match:
                quarters[f"{match.group(1)}-{match.group(2)}"] = response.urljoin(href)
        if not quarters:
            self.logger.error("No quarter links found on %s", response.url)
        for quarter in self.only:
            if quarter not in quarters:
                self.logger.warning("Quarter %s is not listed on the site", quarter)
        for quarter, url in sorted(quarters.items()):
            if self.wanted(quarter):
                yield scrapy.Request(
                    url,
                    callback=self.parse_quarter,
                    errback=self.page_failed,
                    cb_kwargs={"quarter": quarter, "is_past": quarter < max(quarters)},
                    dont_filter=True,
                )

    def parse_quarter(self, response, quarter, is_past=False):
        # The label comes from the link, so check it against the page itself
        # before saving anything under that name.
        shown = response.css("#quarters-dropdown")
        year, number = quarter.split("-")
        if shown.attrib.get("data-fiscal-year") != year or shown.attrib.get(
            "data-quarter-name"
        ) != QUARTER_NAMES.get(number):
            self.logger.error(
                "Page for quarter %s shows another period (%s %s); skipped",
                quarter,
                shown.attrib.get("data-fiscal-year"),
                shown.attrib.get("data-quarter-name"),
            )
            return
        period = response.css("#quarters-dropdown-text::text").get("").strip()

        hrefs = response.css("a::attr(href)").getall()
        summary = next(filter(None, map(SUMMARY_CSV.search, hrefs)), None)
        if not summary:
            self.logger.warning("No summary CSV link for quarter %s", quarter)
            return
        yield self.file_item(
            "summary",
            response.urljoin(summary.group(0)),
            filename=f"members-summary-{quarter}.csv",
            quarter=quarter,
            period=period,
            immutable=is_past,
        )
        if self.details:
            yield from self.detail_items(response, hrefs, quarter, summary.group(1), is_past)

    def detail_items(self, response, hrefs, quarter, report_id, is_past):
        """One CSV per MP and kind that has a link (zero amounts have none).

        A detail page's CSV address is made of the quarter's report id and the
        member id, both known here, so the page itself need not be fetched.
        """
        details = {m.groups() for m in map(DETAIL_LINK.search, hrefs) if m}
        if not details:
            self.logger.warning("No detail links for quarter %s", quarter)
        for kind, member_id in sorted(details):
            path = DETAIL_CSV.format(kind=kind, report_id=report_id, member_id=member_id)
            yield self.file_item(
                f"{kind}/{quarter}",
                response.urljoin(path),
                filename=f"{kind}-{quarter}-{member_id}.csv",
                quarter=quarter,
                kind=kind,
                member_id=member_id,
                immutable=is_past,
            )
