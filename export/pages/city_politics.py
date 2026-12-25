"""Blocks of politics_money.json about Toronto: contributions in a city election, and who lobbies whom.

The rules of DESIGN.md, section 3.5, hold here too. No donor is named, and no figure rests on fewer than
FEWEST_CONTRIBUTIONS. Lobbyists and City staff are not named; elected members are. A client is named only
if the register says it is an organization, or its own name does. Contacts and contributions are never set
beside votes or contracts.
"""

import re
from collections import defaultdict
from datetime import date

from export import headlines as say
from export.common import (
    bar,
    breaks,
    cad,
    compared_stat,
    counted,
    note,
    percent,
    ranked,
    stacked,
    table,
    titled,
)
from export.config import (
    CITY_ELECTION,
    CITY_OFFICES,
    CONTACT_BARS,
    CONTACTS_FROM,
    FEWEST_CONTRIBUTIONS,
    LEVEL_LABEL,
    SUBJECT_GROUPS,
)
from export.private import known_names, organization

DONATIONS = "donations.toronto"
REGISTRY = "lobbying.toronto"
CITY = "toronto"
ELECTION = {"level": CITY, "year": CITY_ELECTION}

# Who was contacted: (key, words, kinds of core.lobbying_communications).
OFFICIALS = (
    ("members", "Members of council", ("member",)),
    ("member_staff", "Their staff", ("member_staff",)),
    ("city_staff", "City staff", ("employee",)),
    ("boards", "Agencies, boards and advisers", ("board_member", "board_staff", "adviser")),
)
UNPLACED = "Offices this site could not place"


# --- Contributions in the city election -------------------------------------------------------


def office_key(published):
    return next((key for key, _, pattern in CITY_OFFICES if re.search(pattern, published)), None)


def by_office(db):
    """{office key: its sums}, school boards together. Third-party advertisers are not candidates. Use db.once(...)."""
    if not db.has("core.donations"):
        return {}
    found = {}
    for row in db.rows("donations_by_office", ELECTION):
        key = office_key(row["office"])
        if key:
            sums = found.setdefault(
                key, dict.fromkeys(("recipients", "entries", "amount", "own_amount", "own_entries"), 0)
            )
            for field in sums:
                sums[field] += row[field]
    return {key: sums for key, sums in found.items() if sums["entries"] >= FEWEST_CONTRIBUTIONS}


def election_ref(db, extra=""):
    return db.ref(DONATIONS, extra=extra)


def city_offices(db):
    """What all candidates for each office received together."""
    offices = db.once(by_office)
    bars = [
        bar(
            label,
            cad(offices[key]["amount"]),
            CITY,
            f"{offices[key]['recipients']:,} candidates, {offices[key]['entries']:,} contributions"
            + (
                f"; {percent(offices[key]['own_amount'] / offices[key]['amount'])} from the candidates and their spouses"
                if offices[key]["own_entries"] >= FEWEST_CONTRIBUTIONS
                else ""
            ),
        )
        for key, label, _ in CITY_OFFICES
        if key in offices
    ]
    bars.sort(key=lambda row: -row["value"])
    block = ranked(bars, "cad", str(CITY_ELECTION), [election_ref(db)])
    return titled(block, say.city_offices(block))


def candidates(db):
    """Every candidate with enough contributions to be shown, largest first. Use db.once(...)."""
    rows = db.rows("donations_by_candidate", ELECTION) if db.has("core.donations") else []
    return [{**row, "key": office_key(row["office"])} for row in rows]


def city_mayor(db):
    """Candidates for mayor. Those with few contributions are one bar, if together they have enough."""
    rows = [row for row in db.once(candidates) if row["key"] == "mayor"]
    shown = [row for row in rows if row["entries"] >= FEWEST_CONTRIBUTIONS]
    rest = [row for row in rows if row["entries"] < FEWEST_CONTRIBUTIONS]
    bars = [
        bar(row["recipient"], cad(row["amount"]), CITY, f"{row['entries']:,} contributions") for row in shown
    ]
    if sum(row["entries"] for row in rest) >= FEWEST_CONTRIBUTIONS:
        bars.append(
            bar("All others", cad(sum(row["amount"] for row in rest)), CITY, f"{len(rest)} candidates")
        )
    block = ranked(bars, "cad", str(CITY_ELECTION), [election_ref(db)])
    return titled(block, say.city_mayor(block, sum(row["amount"] for row in rows)))


def city_gift_sizes(db):
    """What part of the money for each office came in contributions of each size, without the candidates' own."""
    if not db.has("core.donations"):
        return None
    cells = defaultdict(lambda: [0, 0])
    for row in db.rows("donations_office_bands", ELECTION):
        if key := office_key(row["office"]):
            cells[key, row["band"]][0] += row["amount"]
            cells[key, row["band"]][1] += row["entries"]
    rows = []
    for key, label, _ in CITY_OFFICES:
        found = {band: cells[key, band] for band in (1, 2, 3, 4)}
        if any(0 < entries < FEWEST_CONTRIBUTIONS for _, entries in found.values()):
            continue
        amounts = [cad(amount) for amount, _ in found.values()]
        if sum(amounts):
            fields = ("up_to_200", "up_to_500", "up_to_1000", "above_1000")
            rows.append({"office": label, **dict(zip(fields, amounts, strict=True))})
    if not rows:
        return None
    block = {
        "headline": None,
        "period_label": str(CITY_ELECTION),
        "rows": rows,
        "sources": [
            election_ref(
                db,
                "Someone who gave several times is counted at the size of each contribution, not of all of them together.",
            )
        ],
    }
    return titled(block, say.city_gift_sizes(block))


def city_candidates(db):
    """The full list, for a file of its own."""
    names = {key: label for key, label, _ in CITY_OFFICES}
    shown = [row for row in db.once(candidates) if row["key"] and row["entries"] >= FEWEST_CONTRIBUTIONS]
    return table(
        [
            {
                "candidate": row["recipient"],
                "office": names[row["key"]],
                "ward": row["district"],
                "amount": cad(row["amount"]),
                "contributions": row["entries"],
            }
            for row in shown
        ],
        [election_ref(db)],
    )


# --- Who lobbies whom ----------------------------------------------------------------------------


def contacts(db):
    """{year: {kind of office-holder: contacts}}, complete years only. Use db.once(...)."""
    if not db.has("core.lobbying_communications"):
        return {}
    through = db.through.get(REGISTRY)
    years = defaultdict(dict)
    for row in db.rows("lobbying_contacts_by_kind", {"level": CITY}):
        # The year that is not over yet is left out.
        if row["year"] >= CONTACTS_FROM and through and date(row["year"], 12, 31) <= through:
            years[row["year"]][row["official_kind"]] = row["contacts"]
    return dict(years)


def newest(db):
    """The newest complete year of contacts, or None."""
    return max(db.once(contacts), default=None)


def registry_ref(db, year, extra=""):
    return db.ref(REGISTRY, date(year, 12, 31), extra=extra, money=False)


def city_contacts(db):
    """Contacts by year and by who was contacted."""
    years = db.once(contacts)
    if not years:
        return None
    last = max(years)
    block = stacked(
        [
            (
                key,
                label,
                {
                    date(year, 1, 1): sum(found.get(kind, 0) for kind in kinds)
                    for year, found in years.items()
                },
            )
            for key, label, kinds in OFFICIALS
        ],
        "year",
        [
            registry_ref(
                db, last, f"Before {CONTACTS_FROM} many contacts have no date, so earlier years are left out."
            )
        ],
        "count",
        events=breaks(REGISTRY),
    )
    return titled(block, say.city_contacts(block))


def city_contacted(db):
    """The offices contacted most. Members of council have one bar together, and the mayor another."""
    year = newest(db)
    if year is None:
        return None
    rows = db.rows("lobbying_contacts_by_office", {"level": CITY, "year": year})
    placed = [row for row in rows if row["institution"]]
    unplaced = sum(row["contacts"] for row in rows if not row["institution"])
    block = ranked(
        [
            bar(
                row["institution"],
                row["contacts"],
                CITY,
                counted(row["registrations"], "registration"),
            )
            for row in placed[:CONTACT_BARS]
        ],
        "count",
        str(year),
        [
            registry_ref(
                db,
                year,
                f"The {CONTACT_BARS} offices contacted most of {len(placed)}. Lobbyists type the name of an office by hand; this site puts the "
                "spellings of one division together.",
            )
        ],
        apart=bar(UNPLACED, unplaced) if unplaced else None,
    )
    return titled(block, say.city_contacted(block, sum(row["contacts"] for row in rows)))


def city_members(db):
    """Contacts with each member of council and their staff."""
    year = newest(db)
    if year is None:
        return None
    rows = db.rows("lobbying_contacts_by_member", {"level": CITY, "year": year})
    return table(
        [
            {
                "member": row["member_name"],
                "year": year,
                "contacts": row["contacts"],
                "in_person": row["in_person"],
                "before": row["before"],
            }
            for row in rows
        ],
        [registry_ref(db, year)],
    )


def subject_groups():
    """SQL for a published subject, or the wider one of SUBJECT_GROUPS that holds it."""
    tests = " ".join(
        f"WHEN regexp_matches(s.subject, '{pattern}', 'i') THEN '{name}'" for name, pattern in SUBJECT_GROUPS
    )
    return f"CASE {tests} ELSE s.subject END"


def city_subjects(db):
    year = newest(db)
    if year is None or not db.has("core.lobbying_subjects"):
        return None
    rows = db.rows("lobbying_contacts_by_subject", {"level": CITY, "year": year}, groups=subject_groups())
    block = ranked(
        [bar(row["subject"], row["contacts"], CITY) for row in rows[:CONTACT_BARS]],
        "count",
        str(year),
        [
            registry_ref(
                db,
                year,
                "A registration can have up to three subjects, and its contacts count under each: never add the bars.",
            )
        ],
    )
    return titled(block, say.city_subjects(block, sum(db.once(contacts)[year].values())))


def shown_name(row, known):
    """A client's name if it is plainly an organization's, and not one with the lobbyist's own name in it."""
    if row["is_own_name"]:
        return None
    return row["client"] if row["is_organization"] else organization(row["client"], known)


def clients(db):
    """Clients with a recent contact or an active registration; ``name`` is None for one that may be a person."""
    year = newest(db)
    if year is None:
        return []
    db.setup("vendor_key")
    return [
        {**row, "name": shown_name(row, db.once(known_names))}
        for row in db.rows("lobbying_contacts_by_client", {"level": CITY, "year": year})
    ]


def city_clients(db):
    """The organizations whose lobbyists reported most contacts."""
    year = newest(db)
    rows = db.once(clients)
    named = [row for row in rows if row["name"] and row["contacts"]]
    hidden = sum(row["contacts"] for row in rows if not row["name"])
    if not named:
        return None
    block = ranked(
        [
            bar(row["name"], row["contacts"], CITY, counted(row["registrations"], "active registration"))
            for row in named[:CONTACT_BARS]
        ],
        "count",
        str(year),
        [
            registry_ref(
                db,
                year,
                "Clients of consultants, and organizations with lobbyists on their own staff. A message sent to every member of council counts once "
                "for each of them.",
            )
        ],
        apart=bar(
            "Names not shown",
            hidden,
            None,
            "Neither the register nor the name says that it is an organization, so it may be a person",
        )
        if hidden
        else None,
    )
    return titled(block, say.city_clients(block))


def client_list(db):
    year = newest(db)
    return table(
        [
            {
                "client": row["name"],
                "year": year,
                "contacts": row["contacts"],
                "before": row["before"],
                "registrations": row["registrations"],
            }
            for row in db.once(clients)
            if row["name"]
        ],
        [registry_ref(db, year)] if year else [],
    )


def city_funding(db):
    """How many active registrations say that the client gets money from a government."""
    rows = db.rows("lobbying_funding", {"level": CITY}) if db.has("core.lobbying_funding") else []
    if not rows:
        return None
    through = db.through[REGISTRY]
    block = ranked(
        [
            bar(
                "Another government, or not clear"
                if row["funder"] == "other"
                else LEVEL_LABEL[row["funder"]],
                row["registrations"],
                None if row["funder"] == "other" else row["funder"],
            )
            for row in rows
        ],
        "count",
        f"{through:%B} {through.day}, {through.year}",
        [
            db.ref(
                REGISTRY,
                money=False,
                extra="As the client answered the registry's own question. It asks for no amounts. A client can name several governments: never add the bars.",
            )
        ],
    )
    active = db.rows("lobbying_by_type", {"level": CITY})
    return titled(block, say.city_funding(block, sum(row["registrations"] for row in active)))


# --- For the page ----------------------------------------------------------------------------------


def city_blocks(db):
    return {
        "city_offices": city_offices(db),
        "city_mayor": city_mayor(db),
        "city_gift_sizes": city_gift_sizes(db),
        "city_contacts": city_contacts(db),
        "city_contacted": city_contacted(db),
        "city_members": city_members(db),
        "city_subjects": city_subjects(db),
        "city_clients": city_clients(db),
        "city_funding": city_funding(db),
    }


def city_lists(db):
    """Files of the folder politics_money/, None for one without rows. Use db.once(...)."""
    return {"city_candidates": city_candidates(db), "city_clients": client_list(db)}


def city_stats(db):
    totals = {date(year, 1, 1): sum(found.values()) for year, found in db.once(contacts).items()}
    return compared_stat(
        "city_contacts",
        "Contacts lobbyists reported in Toronto",
        "count",
        totals,
        lambda end: registry_ref(db, end.year),
        convert=round,
    )


def city_notes(db):
    found = []
    if db.once(by_office):
        found += [
            note(
                "One election only",
                f"The City publishes contributions as data for {CITY_ELECTION} only. The statements of other elections are in its own search.",
                "city_offices",
            ),
            note(
                "Few contributions, no figure",
                f"Candidates with fewer than {FEWEST_CONTRIBUTIONS} contributions are left out of the list, because the figure would show what one "
                "person gave.",
                "city_mayor",
            ),
        ]
    year = newest(db)
    if year:
        reports = sum(
            row["reports"]
            for row in db.rows("lobbying_contacts_by_kind", {"level": CITY})
            if row["year"] == year
        )
        found += [
            note(
                "What a contact shows",
                "That a lobbyist wrote to, called or met an office-holder about a registered subject. Not what was said, or that anything followed. "
                "Lobbying is legal, and those who do it must report it within days.",
                "city_contacts",
            ),
            note(
                "Counted once here",
                f"The City's registrar counts a meeting once for each lobbyist who reports it: {reports:,} for {year} in the registry's file.",
                "city_contacts",
            ),
            note(
                "Why some offices are contacted more",
                "Those that review building plans, run roads or buy goods deal with companies every day, and a member with much construction in the "
                "ward, or who chairs a committee, is asked for more meetings.",
                "city_contacted",
            ),
            note(
                "Being contacted is not a choice",
                "Lobbyists decide whom to contact, and they do the reporting. The numbers say nothing about how a member acted.",
                "city_members",
            ),
        ]
    return found
