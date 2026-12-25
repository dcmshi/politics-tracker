"""votes.json and votes/<level>.json: bills and votes on public money, by party and by member.

    votes.json           the page: how each party voted, by fiscal year or council term
    votes/<level>.json   every measure, every vote and every member's ballots

What these files must not be read as saying is carried in them, in "cautions" and "notes".
"""

from collections import defaultdict

from export import headlines as say
from export.common import answer, iso, note, party_name, stat, titled
from export.config import GOVERNMENTS, LEVEL_LABEL
from export.pages.politicians import day_if_known, vote_url
from ingest.accountability import KINDS

BALLOT_LETTER = {"yes": "y", "no": "n", "paired": "p", "absent": "a", "other": "o"}
NO_BALLOT = "."
# Ballots printed for nobody in particular ("Acting Speaker"), or for a name two members share.
NOT_IDENTIFIED = "Not identified"


def votes(db):
    found = db.once(measures)
    levels = [
        {"level": level, "periods": periods(db, level, page), "cautions": page["cautions"]}
        for level, page in found.items()
    ]
    newest = next(
        (block for row in levels for period in row["periods"] if (block := period["by_party"])), None
    )
    return {
        **answer(newest),
        "stats": [stats(db, level, page) for level, page in found.items()],
        "levels": levels or None,
        "notes": NOTES,
    }


def vote_files(db):
    return db.once(measures)


def measures(db):
    """{level: its measures, votes and ballots}, for every government with any."""
    if not db.has("core.money_items"):
        return {}
    pages = {level: level_file(db, level) for level in GOVERNMENTS}
    return {level: page for level, page in pages.items() if page}


def stats(db, level, page):
    years = sorted({item["fiscal_year"] for item in page["items"] if item["fiscal_year"]})
    covered = f"{years[0]} to {years[-1]}; " if years else ""
    return stat(
        f"{level}_votes",
        f"{LEVEL_LABEL[level]} votes on public money",
        len(page["votes"]),
        "count",
        f"{covered}{sum(vote['decides'] for vote in page['votes']):,} decided a measure",
        source(db, level),
    )


def source(db, level):
    key = GOVERNMENTS[level].ballots_source
    return db.ref(key)


# --- How each party voted -------------------------------------------------------


def periods(db, level, page):
    """Measures grouped by fiscal year, or by council term where there are no parties to compare."""
    by_term = GOVERNMENTS[level].votes_by == "session"
    groups = defaultdict(list)
    for index, item in enumerate(page["items"]):
        groups[item["session" if by_term else "fiscal_year"]].append((index, item))
    result = []
    for key in sorted(groups, key=lambda key: key or "", reverse=True):
        items = [item for _, item in groups[key]]
        held = [page["votes"][place] for item in items for place in item["votes"]]
        deciding = [vote for vote in held if vote["decides"]]
        label = (key.replace("-", "–") + " council term" if by_term else key) if key else "Year not stated"
        result.append(
            {
                "key": key or "unstated",
                "label": label,
                "years": sorted({item["fiscal_year"] for item in items if item["fiscal_year"]}),
                "items": [index for index, _ in groups[key]],
                "votes": len(held),
                "deciding": len(deciding),
                "deciding_with_ballots": sum(vote["parties"] is not None for vote in deciding),
                "by_party": by_party(db, level, f"the {label}" if by_term else key, deciding),
            }
        )
    return result


def by_party(db, level, period, deciding):
    """Ballots on the votes that decided a measure, added up by party."""
    counted = [vote for vote in deciding if vote["parties"]]
    if not counted or not period:
        return None
    tally = defaultdict(lambda: {"yes": 0, "no": 0, "other": 0})
    for vote in counted:
        for row in vote["parties"]:
            line = tally[row["party"]]
            line["yes"] += row["yes"]
            line["no"] += row["no"]
            line["other"] += row["paired"] + row["absent"] + row["other"]
    rows = [
        {"party": party, **line}
        for party, line in sorted(tally.items(), key=lambda item: (-sum(item[1].values()), item[0]))
    ]
    block = {
        "headline": None,
        "votes": len(counted),
        "rows": rows,
        "sources": [source(db, level)],
    }
    return titled(block, say.party_votes(block, period))


# --- Every measure, vote and ballot ----------------------------------------------


def level_file(db, level):
    items = db.rows("money_items", {"level": level})
    if not items:
        return None
    db.setup("dated_votes")
    rows = db.rows("money_votes", {"level": level})
    ballots = defaultdict(list)
    for row in db.rows("money_ballots", {"level": level}):
        # A chamber without parties is one line, under its own name.
        unknown = GOVERNMENTS[level].chamber if GOVERNMENTS[level].votes_by == "session" else NOT_IDENTIFIED
        party = party_name(row["party"]) or unknown
        ballots[row["vote_id"]].append({**row, "party": party, "own_party": party_name(row["party"])})
    position = {vote["vote_id"]: index for index, vote in enumerate(rows)}
    by_item = defaultdict(list)
    for vote in rows:
        by_item[vote["item_id"]].append(position[vote["vote_id"]])
    used = {item["kind"] for item in items}
    dated = [row["vote_date"] for row in rows if row["vote_date"]]
    with_ballots = [row["vote_date"] for row in rows if row["vote_date"] and ballots[row["vote_id"]]]
    return {
        "level": level,
        "kinds": [{"kind": kind, "description": text} for kind, text in KINDS.items() if kind in used],
        "items": [
            {
                "id": item["item_id"],
                "session": item["session"],
                "number": item["number"],
                "title": item["title"],
                "kind": item["kind"],
                "fiscal_year": item["fiscal_year"],
                "fiscal_year_basis": item["fiscal_year_basis"],
                "status": item["status"],
                "sponsor": item["sponsor"],
                "introduced_date": iso(item["introduced_date"]),
                "latest_date": iso(item["latest_date"]),
                "votes": by_item[item["item_id"]],
            }
            for item in items
        ],
        "votes": [
            {
                "id": vote["vote_id"],
                "item_id": vote["item_id"],
                "date": iso(vote["vote_date"]),
                **day_if_known(vote["vote_date_end"], "date_to"),
                # Never as its date: the item came from a committee, and may have been put off.
                **day_if_known(vote["likely_date"], "likely_date"),
                **day_if_known(vote["likely_date_end"], "likely_date_to"),
                "subject": vote["subject"],
                "stage": vote["stage"],
                "decides": vote["decides"],
                "result": vote["result"],
                "yeas": vote["yeas"],
                "nays": vote["nays"],
                "url": vote_url({**vote, "level": level, "agenda_item": vote["item_id"]}),
                "parties": party_tally(ballots[vote["vote_id"]]) if ballots[vote["vote_id"]] else None,
            }
            for vote in rows
        ],
        "members": member_ballots(ballots, position),
        "cautions": cautions(level, min(dated, default=None), min(with_ballots, default=None)),
        "sources": [source(db, level)],
    }


def party_tally(rows):
    """Ballots by party, largest first."""
    tally = defaultdict(lambda: dict.fromkeys(BALLOT_LETTER, 0))
    for row in rows:
        tally[row["party"]][row["ballot"]] += 1
    return [
        {"party": party, **counts}
        for party, counts in sorted(tally.items(), key=lambda item: (-sum(item[1].values()), item[0]))
    ]


def member_ballots(ballots, position):
    """One line per member: a letter for each entry of "votes", in the same order."""
    members = {}
    for rows in ballots.values():
        for row in rows:
            if row["party"] == NOT_IDENTIFIED:
                continue  # counted in its vote, but no member to list
            member = members.setdefault(
                row["person_name"], {"parties": {}, "districts": {}, "letters": [NO_BALLOT] * len(position)}
            )
            place = position[row["vote_id"]]
            member["letters"][place] = BALLOT_LETTER[row["ballot"]]
            # Members of a council belong to no party, so they have none to list.
            for key, value in (("parties", row["own_party"]), ("districts", row["district"])):
                if value:
                    member[key][value] = min(place, member[key].get(value, place))
    return [
        {
            "name": name,
            # In the order they first appear in, so the last one is the newest.
            "parties": sorted(member["parties"], key=lambda party: (member["parties"][party], party)),
            "districts": sorted(member["districts"], key=lambda place: (member["districts"][place], place)),
            "ballots": "".join(member["letters"]),
        }
        for name, member in sorted(members.items())
    ]


# --- Words ----------------------------------------------------------------------

VOICE = "Many of these bills pass on a voice vote, which leaves no record of who voted how."
NOT_LISTED = "Members who were absent are not listed."


def cautions(level, first_vote, first_ballot):
    if level == "toronto":
        return [
            "Council votes on each part and amendment of the budget, so one budget has many votes. Most have no published date. Where the "
            "item's number names the meeting that voted, its days are given; otherwise the likely meeting is, and is marked so. The year "
            "of a budget comes from its title or its agenda.",
            "From 2023 the items titled Operating and Capital Budget hold only votes on changes to it, not one to adopt it.",
        ]
    found = [VOICE, NOT_LISTED]
    if first_vote:
        found.append(f"Recorded votes are loaded from {first_vote:%B %Y}.")
    if first_ballot and first_ballot != first_vote:
        found.append(
            f"How each member voted is known only from {first_ballot:%B %Y}. Before that, only the totals are."
        )
    return found


NOTES = [
    note(
        "Voting for money is not the same as being responsible for it",
        "How the money was spent is the minister's and the government's part. A vote on a money measure only says whether a member "
        "agreed to it.",
    ),
    note(
        "Only deciding votes are about the measure itself",
        "A yes to an amendment can be a vote against the measure, so amendments and votes on procedure are kept apart.",
    ),
    note(
        "Most opposition votes on budgets follow the party",
        "A budget vote is a test of confidence in the government, so members rarely vote against their party on one.",
    ),
    note(
        "Measures are picked by their titles",
        "One whose title does not say that it raises or spends money is missed. Supply bills list amounts by department in schedules "
        "that are not loaded, so a bill cannot be tied to one department here.",
    ),
]
