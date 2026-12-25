"""governments.json: who governed when, for the bands behind a line over time.

Also the pieces other pages use to say who was in office in a period.
"""

from collections import defaultdict
from datetime import date, timedelta

from export.common import iso, party_name
from export.config import GOVERNMENTS, PANDEMIC_YEARS


def governments(db):
    found = governments_by_level(db)
    return {
        "levels": [
            {
                "level": level,
                "bands": [{**government_block(row), "source_url": row["source_url"]} for row in found[level]]
                or None,
                "marked": [pandemic(government)],
            }
            for level, government in GOVERNMENTS.items()
        ],
        "cautions": [
            "A government inherits commitments made before it. Spending in a year is not all that government's choice.",
            "Toronto's council has no parties, so only the mayor is shown.",
        ],
    }


def pandemic(government):
    """The pandemic years as days, from the first of a government's fiscal years to the end of the last."""
    label, starts = PANDEMIC_YEARS
    first = date(min(starts), government.first_month, 1)
    after = date(max(starts) + 1, government.first_month, 1)
    return {
        "label": label.removeprefix("the ").capitalize(),
        "start_date": iso(first),
        "end_date": iso(after - timedelta(days=1)),
    }


def governments_by_level(db):
    """{level: its governments of the day, oldest first}."""
    result = defaultdict(list)
    if db.has("core.governments"):
        for row in db.rows("governments"):
            result[row["level"]].append(row)
    return result


def in_office(rows, start, end):
    """The rows whose time in office touches a period, each with its days inside it."""
    found = []
    for row in rows:
        first, last = max(row["start_date"], start), min(row["end_date"] or end, end)
        if first <= last:
            found.append((row, (last - first).days + 1))
    return found


def government_block(row, days=None):
    block = {
        "leader": row["leader"],
        "leader_title": row["leader_title"],
        "party": party_name(row["party"]),
        "term": row["term"],
        "is_majority": row["is_majority"],
        "start_date": iso(row["start_date"]),
        "end_date": iso(row["end_date"]),
        "note": row["note"],
    }
    return block if days is None else {**block, "days_in_year": days}
