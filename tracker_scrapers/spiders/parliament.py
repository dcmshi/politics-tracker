"""Parliament of Canada: bills (LEGISinfo) and House of Commons recorded votes.

This saves one bill list and one vote list per session. The sessions come from
the menu on the LEGISinfo page, from first_session in sources.yaml on, so a new
one is picked up by itself. The lists of the newest session are checked on every
run; earlier sessions are over, so their lists are final.

A vote list says what was voted on and the totals. How every MP voted is one
more request per vote (several hundred per session), made when "ballots" is true
in sources.yaml. A recorded vote does not change afterwards, so only the votes
that are not on disk yet are fetched; delete a file to fetch it again.

only= takes sessions, or "bills" / "votes" for that list in every session.

Usage:
    uv run scrapy crawl parliament
    uv run scrapy crawl parliament -a only=44-1,45-1 -a ballots=0
"""

import re

import scrapy

from tracker_scrapers.base import TrackerSpider


def session_number(session):
    """Session "45-10" as (45, 10), so that sessions sort by number and not by spelling."""
    parliament, number = session.split("-")
    return int(parliament), int(number)


class ParliamentSpider(TrackerSpider):
    name = "parliament"

    def __init__(self, ballots="", **kwargs):
        super().__init__(**kwargs)
        self.ballots = self.option("ballots", ballots)

    async def start(self):
        yield scrapy.Request(self.config["sessions_url"], callback=self.parse_sessions)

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
                yield self.file_item(
                    "bills",
                    self.config["bills_url"].format(session=session),
                    filename=f"legisinfo-bills-{session}.json",
                    session=session,
                    **expiry,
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
                        errback=self.votes_failed,
                        cb_kwargs={"session": session},
                    )

    def votes_failed(self, failure):
        self.logger.error(
            "No vote list for session %s, so no ballots: %s",
            failure.request.cb_kwargs["session"],
            failure.value,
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
