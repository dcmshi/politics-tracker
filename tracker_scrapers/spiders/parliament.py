"""Parliament of Canada: bills (LEGISinfo) and House of Commons recorded votes.

By default this saves one bill list and one vote list per session. Each vote
list says what was voted on and the totals, not how each MP voted. The lists of
the newest session in sources.yaml are checked on every run; earlier sessions
are over, so their lists are final.

Add -a ballots=1 to also save how every MP voted on every vote. That is one
request per vote (several hundred per session), so it takes a while the first
time. A recorded vote does not change afterwards, so later runs only fetch
votes that are not on disk yet; delete a file to fetch it again.

only= takes sessions, or "bills" / "votes" for that list in every session.

Usage:
    uv run scrapy crawl parliament
    uv run scrapy crawl parliament -a only=44-1,45-1 -a ballots=1
"""

import scrapy

from tracker_scrapers.base import TrackerSpider


class ParliamentSpider(TrackerSpider):
    name = "parliament"

    def __init__(self, ballots="", **kwargs):
        super().__init__(**kwargs)
        self.ballots = bool(ballots)

    def list_expiry(self, session):
        """When to fetch a session's bill and vote lists again (see file_item)."""
        newest = max(self.config["sessions"], key=lambda name: [int(part) for part in name.split("-")])
        return {"expires_days": 0} if session == newest else {"immutable": True}

    async def start(self):
        for session in self.config["sessions"]:
            if self.wanted("bills") or self.wanted(session):
                # Without a session the site returns the current one only.
                yield self.file_item(
                    "bills",
                    self.config["bills_url"].format(session=session),
                    filename=f"legisinfo-bills-{session}.json",
                    session=session,
                    **self.list_expiry(session),
                )
            if self.wanted("votes") or self.wanted(session):
                url = self.config["votes_url"].format(session=session)
                yield self.file_item(
                    "votes",
                    url,
                    filename=f"votes-{session}.xml",
                    session=session,
                    **self.list_expiry(session),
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
