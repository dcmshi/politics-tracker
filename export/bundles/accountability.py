"""accountability/: signals by initiative, votes on public money, and who held office.

    accountability/governments.json          who governed when, for bands behind a time series
    accountability/signals.json              every initiative with a signal, and all its signals
    accountability/money-votes/<level>.json  bills and votes on public money, by party and member
    accountability/ridings.json              federal grants by riding, with who held it that day

What these files must not be read as saying is carried in them, in "cautions".
"""

from collections import defaultdict
from itertools import groupby

from export.bundles.explore import slug
from export.bundles.nodes import government_block, governments_by_level
from export.common import any_source_ref, cad, iso, share, year_label
from export.config import GOVERNMENTS
from export.pages.politicians import vote_url
from export.signals import SIGNALS, signal_rows
from ingest.accountability import KINDS

CASES_SHOWN = 20  # per initiative and signal, largest first


def accountability(db):
    ready = db.has("core.organization_names")
    pages = {
        "governments": governments_page(db),
        "signals": signals_page(db, ready),
        "ridings": ridings_page(db),
    }
    for level in GOVERNMENTS:
        pages[f"money-votes/{level}"] = money_votes_page(db, level)
    return pages


# --- Governments --------------------------------------------------------------


def governments_page(db):
    found = governments_by_level(db)
    return {
        "levels": [
            {
                "level": level,
                "label": government.label,
                "bands": [{**government_block(row), "source_url": row["source_url"]} for row in found[level]]
                or None,
            }
            for level, government in GOVERNMENTS.items()
        ],
        "cautions": [
            "A government inherits commitments made before it. Spending in a year is not all that government's choice.",
            "Toronto's council has no parties, so only the mayor is shown.",
        ],
    }


# --- Signals ------------------------------------------------------------------


def signals_page(db, ready):
    initiatives = {}
    if ready:
        db.setup("spending_by_year", "suspect_awards", "vendor_key", "contracts")
        names = {}
        for level in GOVERNMENTS:
            for row in db.rows("explore_organizations", {"level": level}):
                names[level, row["organization_id"]] = row["name"]
        for signal in SIGNALS:
            rows = signal_rows(db, signal)
            rows.sort(key=lambda row: (row["level"], row["organization_id"], row["program"] or ""))
            for (level, organization_id, program), group in groupby(
                rows, key=lambda row: (row["level"], row["organization_id"], row["program"])
            ):
                parts = [level, organization_id, *([slug(program)] if program else [])]
                initiative = initiatives.setdefault(
                    "/".join(parts),
                    {
                        "id": "/".join(parts),
                        "level": level,
                        "organization_id": organization_id,
                        "organization": names[level, organization_id],
                        "program": program,
                        "program_id": slug(program) if program else None,
                        "amount_at_stake": None,
                        "signals": [],
                        "explore_path": f"explore/{level}/organizations/{organization_id}.json",
                    },
                )
                initiative["signals"].append(signal_block(signal, list(group)))
    for initiative in initiatives.values():
        # Signals can be about the same dollars, so the largest counts and they are not added up.
        initiative["amount_at_stake"] = max(
            (block["amount"] for block in initiative["signals"] if block["amount"] is not None), default=None
        )
    ordered = sorted(initiatives.values(), key=lambda row: (-(row["amount_at_stake"] or 0), row["id"]))
    return {
        "signals": [
            {
                "id": signal.id,
                "label": signal.label,
                "measure": signal.measure,
                "rule": signal.rule,
                "ordinary_reason": signal.ordinary_reason,
                "metric_label": signal.metric_label,
                "metric_unit": signal.metric_unit,
                "amount_label": signal.amount_label,
                "initiatives": sum(
                    block["signal"] == signal.id for row in ordered for block in row["signals"]
                ),
                "sources": [any_source_ref(run.source, None) for run in signal.runs],
            }
            for signal in SIGNALS
        ],
        "initiatives": ordered or None,
        "cautions": [
            "A signal is a prompt for a closer look, not proof of waste or wrongdoing.",
            "Amounts at stake are the size of what is worth asking about, not money lost. An initiative's signals can be about "
            "the same dollars, so they are not added together.",
            "Each amount is in the fiscal year it occurred in. Contracts also show the year they were awarded, which may have "
            "been under another government.",
            "The federal government publishes far more detail than Ontario or Toronto, so it has more signals.",
            "Auditors' findings are not covered yet: they are published as reports, not data.",
        ],
    }


def signal_block(signal, rows):
    def number(value):
        return share(value) if signal.metric_unit == "percent" else value

    years = defaultdict(list)
    cases = defaultdict(list)
    for row in rows:
        years[row["year_start"]].append(row)
        if row["case_name"]:
            cases[row.get("case_id") or (row["case_name"], row["year_start"], row["case_detail"])].append(row)
    has_amount = any(row["amount"] is not None for row in rows)
    # With cases, a year's metric belongs to one case and not to the year.
    per_case = any(row.get("case_id") for row in rows)
    ordered = sorted(
        cases.values(),
        key=lambda group: (
            -sum(row["amount"] or 0 for row in group),
            group[0]["case_name"],
            group[0]["year_start"],
            group[0]["case_detail"] or "",
        ),
    )
    case_blocks = [
        {
            "name": group[0]["case_name"],
            "detail": " ".join((group[0]["case_detail"] or "").split())[:200] or None,
            "metric": number(group[0]["metric"]) if per_case else None,
            "amount": cad(sum(row["amount"] for row in group)) if has_amount else None,
            "original_amount": cad(group[0]["base_amount"]) if per_case else None,
            "award_year": year_label(group[0]["award_year_start"]) if group[0]["award_year_start"] else None,
            "years": [
                {"fiscal_year": year_label(row["year_start"]), "amount": cad(row["amount"])}
                for row in sorted(group, key=lambda row: row["year_start"])
            ],
        }
        for group in ordered[:CASES_SHOWN]
    ]
    return {
        "signal": signal.id,
        "metric": number(rows[0].get("overall_metric") or max(row["metric"] for row in rows)),
        "amount": cad(sum(row["amount"] for row in rows)) if has_amount else None,
        "years": [
            {
                "fiscal_year": year_label(start),
                "metric": None if per_case else number(group[0]["metric"]),
                "amount": cad(sum(row["amount"] for row in group)) if has_amount else None,
                "base_amount": cad(group[0]["base_amount"]) if not per_case else None,
                "count": len(group) if per_case else group[0]["count"],
                "base_count": group[0]["base_count"],
            }
            for start, group in sorted(years.items())
        ],
        "cases": case_blocks,
        "cases_total": len(ordered),
    }


# --- Votes on public money ----------------------------------------------------

BALLOT_LETTER = {"yes": "y", "no": "n", "paired": "p", "absent": "a", "other": "o"}
NO_BALLOT = "."


def money_votes_page(db, level):
    page = {
        "level": level,
        "label": GOVERNMENTS[level].label,
        "kinds": None,
        "items": None,
        "votes": None,
        "ballot_letters": {
            **{letter: name for name, letter in BALLOT_LETTER.items()},
            NO_BALLOT: "no ballot recorded",
        },
        "members": None,
        "coverage": None,
        "cautions": MONEY_CAUTIONS + MONEY_CAUTIONS_BY_LEVEL[level],
    }
    items = db.rows("money_items", {"level": level}) if db.has("core.money_items") else []
    if not items:
        return page
    votes = db.rows("money_votes", {"level": level})
    ballots = defaultdict(list)
    for row in db.rows("money_ballots", {"level": level}):
        ballots[row["vote_id"]].append(row)
    position = {vote["vote_id"]: index for index, vote in enumerate(votes)}
    by_item = defaultdict(list)
    for vote in votes:
        by_item[vote["item_id"]].append(position[vote["vote_id"]])
    used = {item["kind"] for item in items}
    page["kinds"] = [{"kind": kind, "description": text} for kind, text in KINDS.items() if kind in used]
    page["items"] = [
        {
            "id": item["item_id"],
            "session": item["session"],
            "number": item["number"],
            "title": item["title"],
            "kind": item["kind"],
            "fiscal_year": item["fiscal_year"],
            "fiscal_year_basis": item["fiscal_year_basis"],
            "status": item["status"],
            "introduced_date": iso(item["introduced_date"]),
            "latest_date": iso(item["latest_date"]),
            "votes": by_item[item["item_id"]],
        }
        for item in items
    ]
    page["votes"] = [
        {
            "id": vote["vote_id"],
            "item_id": vote["item_id"],
            "date": iso(vote["vote_date"]),
            "subject": vote["subject"],
            "stage": vote["stage"],
            "decides": vote["decides"],
            "result": vote["result"],
            "yeas": vote["yeas"],
            "nays": vote["nays"],
            "url": vote_url(
                {
                    "level": level,
                    "vote_id": vote["vote_id"],
                    "agenda_item": vote["item_id"] if level == "toronto" else None,
                }
            ),
            "parties": party_tally(ballots[vote["vote_id"]]) if ballots[vote["vote_id"]] else None,
        }
        for vote in votes
    ]
    page["members"] = member_ballots(ballots, position)
    page["coverage"] = {
        "items": len(items),
        "items_with_votes": sum(bool(by_item[item["item_id"]]) for item in items),
        "items_with_fiscal_year": sum(item["fiscal_year"] is not None for item in items),
        "votes": len(votes),
        "votes_with_ballots": sum(bool(ballots[vote["vote_id"]]) for vote in votes),
    }
    return page


def party_tally(rows):
    """Ballots by party, largest first. In Toronto, which has no parties, one line for council."""
    tally = defaultdict(lambda: dict.fromkeys(BALLOT_LETTER, 0))
    for row in rows:
        tally[row["party"]][row["ballot"]] += 1
    return [
        {"party": party, **counts}
        for party, counts in sorted(tally.items(), key=lambda item: (-sum(item[1].values()), item[0] or ""))
    ]


def member_ballots(ballots, position):
    """One line per member: a letter for each entry of "votes", in the same order."""
    members = {}
    for rows in ballots.values():
        for row in rows:
            member = members.setdefault(
                row["person_name"], {"parties": {}, "districts": {}, "letters": [NO_BALLOT] * len(position)}
            )
            place = position[row["vote_id"]]
            member["letters"][place] = BALLOT_LETTER[row["ballot"]]
            for key, value in (("parties", row["party"]), ("districts", row["district"])):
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


MONEY_CAUTIONS = [
    "Voting for or against a money measure is not the same as being responsible for how the money was spent. That is the "
    "minister's and the government's part.",
    "Measures are picked by their titles. One whose title does not say it raises or spends money is missed.",
    "A yes to an amendment can be a vote against the measure. Only votes marked as deciding are about the measure itself.",
]
MONEY_CAUTIONS_BY_LEVEL = {
    "federal": [
        "Many money bills pass on a voice vote, which leaves no record of who voted how.",
        "The House does not list who was absent. Individual ballots are loaded from November 2021.",
    ],
    "ontario": [
        "Covers August 2022 onward. Many bills pass on a voice vote, which leaves no record of who voted how.",
        "Absent members are not listed.",
    ],
    "toronto": [
        "Council votes on each part and amendment of the budget, so one budget has many votes. Most have no published date; the "
        "agenda year is used.",
        "From 2023 the items titled Operating and Capital Budget hold only votes on changes to it, not one to adopt it.",
    ],
}


# --- Money to a riding --------------------------------------------------------


def ridings_page(db):
    page = {
        "level": "federal",
        "years": None,
        "ridings": None,
        "source": any_source_ref("federal.grants", None),
        "cautions": [
            "A riding is where the recipient is based, not where the money was used.",
            "National organizations with a head office in a riding inflate its total. The largest recipient is shown for that reason.",
            "A member of Parliament does not decide these grants. The member shown is the one who held the riding on the day of "
            "the agreement.",
            "Most grants state no riding, so totals are only part of what a riding received, and years cannot be compared.",
            "Amounts are the whole value agreed, often for many years. Publication before 2018 is incomplete.",
        ],
    }
    if not db.has("core.riding_names") or not db.has("core.member_terms"):
        return page
    db.setup("riding_grants")
    outcomes = defaultdict(dict)
    for row in db.rows("riding_match"):
        outcomes[row["year_start"]][row["outcome"]] = row
    page["years"] = [
        {
            "fiscal_year": year_label(start),
            "grants": sum(row["grants"] for row in found.values()),
            "value": cad(sum(row["value"] for row in found.values())),
            "linked_share_of_grants": share(
                found.get("linked", {}).get("grants", 0), sum(row["grants"] for row in found.values())
            ),
            "outcomes": [
                {"outcome": outcome, "grants": row["grants"], "value": cad(row["value"])}
                for outcome, row in sorted(found.items())
            ],
        }
        for start, found in sorted(outcomes.items())
    ] or None
    money = defaultdict(lambda: defaultdict(list))
    for row in db.rows("riding_years"):
        money[row["district_key"]][row["year_start"]].append(row)
    ridings = []
    for key, group in groupby(db.rows("riding_members"), key=lambda row: row["district_key"]):
        holders = list(group)
        index = {(row["person_id"], row["party"]): place for place, row in enumerate(holders)}
        ridings.append(
            {
                "id": key,
                "name": holders[-1]["district"],
                "province": holders[-1]["province"],
                "members": [
                    {
                        "name": row["person_name"],
                        "party": row["party"],
                        "start_date": iso(row["start_date"]),
                        "end_date": iso(row["end_date"]),
                    }
                    for row in holders
                ],
                "years": [
                    {
                        "fiscal_year": year_label(start),
                        "member": index[row["person_id"], row["party"]],
                        "grants": row["grants"],
                        "value": cad(row["value"]),
                        "largest_recipient": row["largest_recipient"],
                        "largest_value": cad(row["largest_value"]),
                    }
                    for start, rows in sorted(money[key].items())
                    for row in rows
                ],
            }
        )
    page["ridings"] = sorted(ridings, key=lambda row: (row["name"], row["id"])) or None
    return page
