"""Parliament of Canada: bills (LEGISinfo) and House of Commons recorded votes.

This saves one bill list and one vote list per session. The sessions come from
the menu on the LEGISinfo page, from first_session in sources.yaml on, so a new
one is picked up by itself. The lists of the newest session are checked on every
run; earlier sessions are over, so their lists are final.

A vote list says what was voted on and the totals. How every MP voted is one
more request per vote (several hundred per session), made when "ballots" is true
in sources.yaml. A recorded vote does not change afterwards, so only the votes
that are not on disk yet are fetched; delete a file to fetch it again.

The bill lists leave the sponsor blank. Each bill's own file has it, and is made
when "bill_details" is true: once for a finished session, and again for a bill of
the newest session that has passed another stage.

only= takes sessions, or "bills" / "votes" for that list in every session.

Usage:
    uv run scrapy crawl parliament
    uv run scrapy crawl parliament -a only=44-1,45-1 -a ballots=0
    uv run scrapy crawl parliament -a only=bills
"""

import re

import scrapy

from tracker_scrapers.base import TrackerSpider

# The fields of a bill that say when it passed each stage.
STAGE_DATE = re.compile(r"(Passed|Received)\w+DateTime")


def session_number(session):
    """Session "45-10" as (45, 10), so that sessions sort by number and not by spelling."""
    parliament, number = session.split("-")
    return int(parliament), int(number)


class ParliamentSpider(TrackerSpider):
    name = "parliament"

    def __init__(self, ballots="", bill_details="", **kwargs):
        super().__init__(**kwargs)
        self.ballots = self.option("ballots", ballots)
        self.bill_details = self.option("bill_details", bill_details)

    async def start(self):
        yield scrapy.Request(
            self.config["sessions_url"], callback=self.parse_sessions, errback=self.page_failed
        )

    def parse_sessions(self, response):
        """Queue the lists of every session offered by the page's session menu."""
        listed = response.css('[data-input="parlsession"]::attr(data-value)').getall()
        first = session_number(self.config["first_session"])
        sessions = sorted(
            {name for name in listed if re.fullmatch(r"\d+-\d+", name) and session_number(name) >= first},
            key=session_number,
        )
        if not sessions:
            self.logger.error("No sessions listed on %s", response.url)
        for session in sessions:
            # When to fetch the session's lists again (see file_item).
            expiry = {"expires_days": 0} if session == sessions[-1] else {"immutable": True}
            if self.wanted("bills") or self.wanted(session):
                # Without a session the site returns the current one only.
                url = self.config["bills_url"].format(session=session)
                yield self.file_item(
                    "bills",
                    url,
                    filename=f"legisinfo-bills-{session}.json",
                    session=session,
                    **expiry,
                )
                if self.bill_details:
                    yield scrapy.Request(
                        url,
                        callback=self.parse_bills,
                        errback=self.page_failed,
                        cb_kwargs={"session": session, "finished": session != sessions[-1]},
                    )
            if self.wanted("votes") or self.wanted(session):
                url = self.config["votes_url"].format(session=session)
                yield self.file_item(
                    "votes",
                    url,
                    filename=f"votes-{session}.xml",
                    session=session,
                    **expiry,
                )
                if self.ballots:
                    yield scrapy.Request(
                        url,
                        callback=self.parse_votes,
                        errback=self.page_failed,
                        cb_kwargs={"session": session},
                    )

    def parse_bills(self, response, session, finished):
        bills = response.json()
        if not bills:
            self.logger.warning("The bill list for session %s is empty", session)
        for bill in bills:
            number = bill["NumberCode"]
            stages = [value for key, value in bill.items() if STAGE_DATE.fullmatch(key) and value]
            yield self.file_item(
                f"bill_details/{session}",
                self.config["bill_url"].format(session=session, number=number.lower()),
                filename=f"bill-{session}-{number}.json",
                session=session,
                last_modified=max(stages, default=None),
                immutable=finished,
            )

    def parse_votes(self, response, session):
        parliament, sitting = session.split("-")
        numbers = response.xpath("//Vote/DecisionDivisionNumber/text()").getall()
        if not numbers:
            self.logger.warning("The vote list for session %s is empty", session)
        for number in map(int, numbers):
            yield self.file_item(
                f"ballots/{session}",
                self.config["ballots_url"].format(parliament=parliament, session=sitting, number=number),
                filename=f"ballots-{session}-{number:04d}.xml",
                session=session,
                vote_number=number,
                immutable=True,
            )
