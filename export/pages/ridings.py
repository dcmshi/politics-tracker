"""ridings.json: federal grants by the riding their recipient is in, with who held it that day."""

from collections import defaultdict
from itertools import groupby

from export import headlines as say
from export.common import (
    any_source_ref,
    cad,
    iso,
    note,
    party_name,
    share,
    source_ref,
    titled,
    year_end,
    year_label,
)

SOURCE = "federal.grants"
MEMBERS = "accountability.parlinfo"


def ridings(db):
    page = {"answer": None, "years": None, "coverage": None, "ridings": None, "sources": [], "notes": NOTES}
    if not db.has("core.riding_names") or not db.has("core.member_terms"):
        return page
    db.setup("riding_grants")
    through = db.through.get(SOURCE)
    page["sources"] = [
        any_source_ref(SOURCE, through),
        source_ref(MEMBERS, None, "Who held each riding, by date."),
    ]
    outcomes = defaultdict(lambda: defaultdict(lambda: {"grants": 0, "value": 0}))
    for row in db.rows("riding_match"):
        outcomes[row["year_start"]][row["outcome"]] = row
    page["years"] = [
        year_row(start, found, bool(through and year_end(start) <= through))
        for start, found in sorted(outcomes.items())
        # A few agreements are dated years ahead, which must be typing errors.
        if through and start <= through
    ] or None
    if not page["years"]:
        return page
    block = {"headline": None, "rows": page["years"], "sources": page["sources"]}
    page["coverage"] = titled(
        {**block, "rows": [coverage_row(row) for row in page["years"]]}, say.linked_grants(page["years"])
    )
    page["answer"] = page["coverage"]["headline"]
    page["ridings"] = riding_rows(db)
    return page


def year_row(start, found, complete):
    grants = sum(row["grants"] for row in found.values())
    return {
        "fiscal_year": year_label(start),
        "complete": complete,
        "grants": grants,
        "value": cad(sum(row["value"] for row in found.values())),
        "linked": found["linked"]["grants"],
        "linked_value": cad(found["linked"]["value"]),
        "linked_share": share(found["linked"]["grants"], grants),
        "no_riding_stated": found["no_riding_stated"]["grants"],
    }


def coverage_row(row):
    return {
        "fiscal_year": row["fiscal_year"],
        "linked": row["linked"],
        "no_riding_stated": row["no_riding_stated"],
        "not_matched": row["grants"] - row["linked"] - row["no_riding_stated"],
    }


def riding_rows(db):
    money = defaultdict(lambda: defaultdict(list))
    for row in db.rows("riding_years"):
        money[row["district_key"]][row["year_start"]].append(row)
    result = []
    for key, group in groupby(db.rows("riding_members"), key=lambda row: row["district_key"]):
        holders = list(group)
        index = {(row["person_id"], row["party"]): place for place, row in enumerate(holders)}
        result.append(
            {
                "id": key,
                "name": holders[-1]["district"],
                "province": holders[-1]["province"],
                "members": [
                    {
                        "name": row["person_name"],
                        "party": party_name(row["party"]),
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
    return sorted(result, key=lambda row: (row["name"], row["id"])) or None


NOTES = [
    note(
        "A riding is where the recipient is based, not where the money was used",
        "National organizations with a head office in a riding inflate its total. The largest recipient is shown for that reason.",
        "ridings",
    ),
    note(
        "A member of Parliament does not decide these grants",
        "The member shown is the one who held the riding on the day of the agreement. That is not a claim that they had a part in it.",
        "ridings",
    ),
    note(
        "Totals are only part of what a riding received",
        "Many grants state no riding, and how many do changes from year to year, so a riding's years cannot be compared with each other.",
        "coverage",
    ),
    note(
        "Amounts are the whole value agreed",
        "An agreement often runs for many years. It is not spending in the year it was signed. Publication before 2018 is incomplete.",
    ),
]
