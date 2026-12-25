"""politics_money.json: private money given to parties and candidates, what the public pays towards it, and lobbying.

Toronto's blocks are in city_politics.py.

Contributions are private money and public support is not, so no chart holds both. Donors are never
named: see DESIGN.md, section 3.5. A figure resting on fewer than FEWEST_CONTRIBUTIONS is not shown, and
is folded into "others" where the chart has such a line, so that it cannot be found by subtraction.
"""

from collections import defaultdict
from datetime import date

from export import headlines as say
from export.common import (
    answer,
    bar,
    breaks,
    cad,
    iso,
    note,
    party_name,
    ranked,
    stacked,
    stat,
    table,
    time_series,
    titled,
    whole,
    year_end,
    year_label,
)
from export.config import (
    FEWEST_CONTRIBUTIONS,
    MIN_PARTY_SHARE,
    PARTY_BARS,
    PARTY_LINES,
    POLITICAL_TAX_CREDIT,
    RIDING_BARS,
    WINDOW,
)
from export.pages.about import access_issues
from export.pages.city_politics import city_blocks, city_lists, city_notes, city_stats

DONATIONS = "donations.elections_canada"
LOBBYING = "lobbying.ontario"
PUBLIC_ACCOUNTS = "public_accounts.transfer_payments"
ONTARIO_PAYMENTS = "ontario.payments"
TAX_CREDIT = "federal_finances.tax_expenditures"

OTHERS = "All other parties"
RECIPIENTS = {
    "party": "Parties",
    "riding_association": "Riding associations",
    "candidate": "Candidates",
    "leadership_contestant": "Leadership contestants",
    "nomination_contestant": "Nomination contestants",
}
DONORS = {
    "individual": "People",
    "business": "Businesses",
    "union": "Unions",
    "organization": "Other organizations",
}
# Small gifts, reported as one total, are by people too.
SAME_DONORS = {"small_total": "individual"}
LOBBYISTS = {
    "consultant": "Consultants working for clients",
    "in_house_organization": "Staff of non-profit organizations",
    "in_house_corporation": "Staff of companies and partnerships",
    "voluntary": "Unpaid lobbyists",
}
# Sources of this page that could not be had, as the first column of ACCESS_LOG.md names them.
WANTED = ("contribution", "campaign spending", "lobby")


def politics_money(db):
    if db.has("core.donations"):
        by_party = parties(db)
        year = newest_year(by_party)
    else:
        by_party, year = [], None
    ranking = party_ranking(db, by_party, year)
    credit = tax_credit(db)
    kinds = recipient_types(db, year)
    return {
        **answer(ranking),
        "stats": [*stats(db, by_party, year, kinds, credit), *city_stats(db)],
        "party_ranking": ranking,
        "parties_over_time": parties_over_time(db, by_party, year),
        "recipient_types": kinds,
        "donors_to_parties": donors(db, year, ("party",), "parties"),
        "donors_to_candidates": donors(
            db,
            year,
            ("riding_association", "candidate", "nomination_contestant", "leadership_contestant"),
            "candidates and riding associations",
        ),
        "gift_sizes": gift_sizes(db, by_party, year),
        "top_ridings": top_ridings(db, year),
        "public_support": public_support(db),
        "tax_credit": credit,
        "ontario_support": ontario_support(db),
        "lobbying": lobbying(db),
        **city_blocks(db),
        "missing": missing(),
        "record_lists": {
            "ridings": len(db.once(riding_rows)) or None,
            **{name: rows and len(rows["rows"]) for name, rows in db.once(city_lists).items()},
        },
        "notes": [*notes(db, by_party, year), *city_notes(db)],
    }


def day_of(year):
    return date(year, 1, 1)


# --- Contributions ----------------------------------------------------------------------------


def parties(db):
    """One row per party and year, under its everyday name: a party can be published under several."""
    merged = {}
    for row in db.rows("donations_by_party_year", {"level": "federal"}):
        key = (row["year"], party_name(row["party"]))
        found = merged.setdefault(
            key,
            {
                "year": key[0],
                "party": key[1],
                "amount": 0,
                "small_total": 0,
                "listed": 0,
                "entries": 0,
                "interim": 0,
            },
        )
        for field in ("amount", "small_total", "listed", "entries"):
            found[field] += row[field] or 0
        found["interim"] += row["amount"] if row["is_interim"] else 0
    return list(merged.values())


def newest_year(rows):
    """The newest year whose yearly returns are in: quarterly ones leave out part of the year."""
    amounts, interim = defaultdict(float), defaultdict(float)
    for row in rows:
        amounts[row["year"]] += row["amount"]
        interim[row["year"]] += row["interim"]
    return max((year for year in amounts if interim[year] <= 0.01 * amounts[year]), default=None)


def unfinished(rows, year):
    """What the charts leave out: a year known only from quarterly returns."""
    later = sorted({row["year"] for row in rows if year and row["year"] > year})
    return (
        f"{' and '.join(str(found) for found in later)} is left out: the parties' yearly returns are not in yet."
        if later
        else ""
    )


def ref(db, rows, year, extra=""):
    return db.ref(
        DONATIONS, date(year, 12, 31), extra=" ".join(filter(None, [extra, unfinished(rows, year)]))
    )


def total_of(rows, year):
    return sum(row["amount"] for row in rows if row["year"] == year)


def party_ranking(db, rows, year):
    """The newest full year: a bar for each of the largest parties and one for all others."""
    found = sorted(
        (row for row in rows if row["year"] == year), key=lambda row: (-row["amount"], row["party"])
    )
    if not found:
        return None
    shown = [row for row in found[:PARTY_BARS] if row["entries"] >= FEWEST_CONTRIBUTIONS]
    rest = [row for row in found if row not in shown]
    bars = [
        bar(row["party"], cad(row["amount"]), remark=f"{row['listed']:,} contributions listed one by one")
        for row in shown
    ]
    if sum(row["entries"] for row in rest) >= FEWEST_CONTRIBUTIONS:
        bars.append(bar(OTHERS, cad(sum(row["amount"] for row in rest)), remark=f"{len(rest)} parties"))
    block = ranked(bars, "cad", str(year), [ref(db, rows, year)])
    if not block:
        return None
    total = total_of(rows, year)
    block["wholes"] = [whole(total, str(year))]
    return titled(block, say.party_money(block, total, total_of(rows, year - 1)))


def parties_over_time(db, rows, year):
    """A line for each party that received most over all years, and one for the others."""
    if year is None:
        return None
    rows = [row for row in rows if row["year"] <= year]
    totals = defaultdict(float)
    for row in rows:
        totals[row["party"]] += row["amount"]
    own = sorted(totals, key=lambda name: (-totals[name], name))[:PARTY_LINES]
    lines, rest = {name: {} for name in own}, defaultdict(float)
    for row in rows:
        if row["party"] in lines and row["entries"] >= FEWEST_CONTRIBUTIONS:
            lines[row["party"]][day_of(row["year"])] = row["amount"]
        else:
            rest[day_of(row["year"])] += row["amount"]
    block = time_series(
        [
            *((f"party_{place}", name, "federal", lines[name]) for place, name in enumerate(own)),
            ("others", OTHERS, "federal", dict(rest)),
        ],
        "year",
        "cad",
        [ref(db, rows, year, "Dollars of each year, not adjusted for inflation.")],
        events=breaks(DONATIONS),
    )
    return titled(block, say.party_lines(block))


def recipient_types(db, year):
    """Each kind of recipient on its own: associations and parties pass money to each other, so never a sum."""
    if year is None:
        return None
    lines = defaultdict(dict)
    for row in db.rows("donations_by_recipient_type", {"level": "federal"}):
        if row["year"] <= year:
            enough = row["entries"] >= FEWEST_CONTRIBUTIONS
            lines[row["recipient_type"]][day_of(row["year"])] = row["amount"] if enough else None
    for values in lines.values():
        # A year without an election or a contest: nobody had anything to report.
        for each in range(min(values).year, year + 1):
            values.setdefault(day_of(each), 0)
    block = time_series(
        [(kind, label, "federal", lines[kind]) for kind, label in RECIPIENTS.items() if kind in lines],
        "year",
        "cad",
        [
            db.ref(
                DONATIONS,
                date(year, 12, 31),
                extra="Candidates report for the year of their election and contestants for that of their contest, so in most years there is little "
                "or nothing from them.",
            )
        ],
        events=breaks(DONATIONS),
    )
    return titled(block, say.recipients(block))


def donors(db, year, recipients, who):
    """What kind of donor gave, by year. A cell too small to show is added to the other organizations'."""
    if year is None:
        return None
    lines = {key: defaultdict(float) for key in DONORS}
    cells = defaultdict(lambda: [0, 0])
    for row in db.rows("donations_by_donor_class", {"recipients": list(recipients)}):
        if row["year"] <= year:
            key = SAME_DONORS.get(row["donor_class"], row["donor_class"])
            key = key if key in DONORS else "organization"
            cell = cells[key, day_of(row["year"])]
            cell[0] += row["amount"]
            cell[1] += row["entries"]
    for (key, day), (amount, entries) in cells.items():
        lines[key if entries >= FEWEST_CONTRIBUTIONS else "organization"][day] += amount
    block = stacked(
        [(key, label, dict(lines[key])) for key, label in DONORS.items() if lines[key]],
        "year",
        [db.ref(DONATIONS, date(year, 12, 31))],
        events=breaks(DONATIONS),
    )
    return titled(block, say.last_business_year(block, who))


def gift_sizes(db, rows, year):
    """For each larger party, what part of its money came in gifts of each size."""
    if year is None:
        return None
    bands = defaultdict(lambda: defaultdict(float))
    hidden = set()
    for row in db.rows(
        "donations_size_bands", {"level": "federal", "year": year, "fewest": FEWEST_CONTRIBUTIONS}
    ):
        name = party_name(row["party"])
        bands[name][row["band"]] += row["amount"] or 0
        if row["is_hidden"]:
            hidden.add(name)
    least = MIN_PARTY_SHARE * total_of(rows, year)
    found = [
        {
            "party": row["party"],
            # The gifts reported as one total are of this size too.
            "up_to_200": cad(bands[row["party"]][1] + row["small_total"]),
            "up_to_500": cad(bands[row["party"]][2]),
            "up_to_1000": cad(bands[row["party"]][3]),
            "above_1000": cad(bands[row["party"]][4]),
        }
        for row in sorted(rows, key=lambda row: (-row["amount"], row["party"]))
        if row["year"] == year and row["amount"] >= least and row["party"] not in hidden
    ]
    if not found:
        return None
    block = {
        "headline": None,
        "period_label": str(year),
        "rows": found,
        "sources": [
            db.ref(
                DONATIONS,
                date(year, 12, 31),
                extra="Someone who gave several times is counted at the size of each gift, not of all their gifts together.",
            )
        ],
    }
    return titled(block, say.gift_sizes(block))


# --- Ridings ----------------------------------------------------------------------------------


def riding_name(published):
    """'Markham--Thornhill' -> 'Markham–Thornhill'."""
    return published.replace("--", "–")


def riding_rows(db):
    """Associations and candidates by riding and party, newest complete years. Use db.once(...)."""
    year = newest_year(parties(db)) if db.has("core.donations") else None
    found = []
    for each in range(year, year - WINDOW, -1) if year else ():
        found += [
            {"year": each, **row}
            for row in db.rows(
                "donations_by_riding",
                {"level": "federal", "first": each, "last": each, "fewest": FEWEST_CONTRIBUTIONS},
            )
        ]
    return found


def top_ridings(db, year):
    rows = [
        row
        for row in db.once(riding_rows)
        if row["year"] == year and row["recipient_type"] == "riding_association"
    ]
    rows.sort(key=lambda row: (-row["amount"], row["district"], row["party"] or ""))
    block = ranked(
        [
            bar(
                riding_name(row["district"]),
                cad(row["amount"]),
                remark=f"{party_name(row['party']) or 'No party stated'}, {row['entries']:,} contributions",
            )
            for row in rows[:RIDING_BARS]
        ],
        "cad",
        str(year),
        [
            db.ref(
                DONATIONS,
                date(year, 12, 31) if year else None,
                extra="An association can receive far more in the year of an election or a nomination.",
            )
        ],
    )
    return titled(block, say.top_riding(block))


def riding_files(db):
    """The full list by riding, in a file of its own."""
    rows = sorted(
        db.once(riding_rows),
        key=lambda row: (
            -row["year"],
            riding_name(row["district"]),
            row["party"] or "",
            row["recipient_type"],
        ),
    )
    listed = table(
        [
            {
                "year": row["year"],
                "riding": riding_name(row["district"]),
                "party": party_name(row["party"]),
                "recipient": row["recipient_type"],
                "amount": cad(row["amount"]),
                "contributions": row["entries"],
            }
            for row in rows
        ],
        [db.ref(DONATIONS, date(rows[0]["year"], 12, 31))] if rows else [],
    )
    return {"ridings": listed} if listed else {}


def politics_lists(db):
    """The files of the folder politics_money/."""
    return {**riding_files(db), **{name: rows for name, rows in db.once(city_lists).items() if rows}}


# --- What the public pays ------------------------------------------------------------------------


def support(db):
    """Use db.once(...)."""
    return db.rows("public_money_for_parties") if db.has("core.payments") else []


def public_support(db):
    """Election costs paid back and, until 2015, the allowance for votes: both from the Public Accounts."""
    lines = defaultdict(lambda: defaultdict(float))
    for row in db.once(support):
        if row["level"] == "federal":
            lines[row["kind"]][row["year_start"]] += row["amount"]
    if not lines:
        return None
    block = time_series(
        [
            (key, label, "federal", dict(lines[key]))
            for key, label in (
                ("election_costs", "Election costs paid back"),
                ("allowance", "Allowance to parties"),
            )
            if key in lines
        ],
        "year",
        "cad",
        [
            db.ref(
                PUBLIC_ACCOUNTS,
                extra="Election costs include help with the cost of audits, which for riding associations was reported with the allowance from "
                "2008–09 to 2014–15. An election's costs are estimated first and settled later, so a year can be below zero.",
            )
        ],
        events=breaks(PUBLIC_ACCOUNTS),
    )
    return titled(block, say.public_costs(block))


def tax_credit(db):
    rows = (
        db.rows("political_tax_credit", {"credit": POLITICAL_TAX_CREDIT}) if db.has("core.finances") else []
    )
    if not rows:
        return None
    projected = [row["year_start"] for row in rows if row["is_projection"]]
    block = time_series(
        [
            (
                "credit",
                "Tax credit for political contributions",
                "federal",
                {row["year_start"]: row["amount"] for row in rows},
            )
        ],
        "year",
        "cad",
        [db.ref(TAX_CREDIT)],
        partial_after=min(projected, default=None),
        partial_label="Projected",
    )
    return titled(block, say.tax_credit(block))


def ontario_support(db):
    """Payments of Ontario's election office to parties by name."""
    lines = defaultdict(lambda: defaultdict(float))
    for row in db.once(support):
        if row["level"] == "ontario":
            lines[party_name(row["party"])][row["year_start"]] += row["amount"]
    if not lines:
        return None
    own = sorted(lines, key=lambda name: (-sum(lines[name].values()), name))
    block = time_series(
        [(f"party_{place}", name, "ontario", dict(lines[name])) for place, name in enumerate(own)],
        "year",
        "cad",
        [
            db.ref(
                ONTARIO_PAYMENTS,
                extra="Allowances and election costs paid back, which the list does not tell apart. Only payments to parties by name: those to "
                "candidates and riding associations are not told apart from the election office's other payments.",
            )
        ],
    )
    return titled(block, say.provincial_parties(block))


# --- Lobbying, and what is missing ------------------------------------------------------------------


def lobbying(db):
    """How many registrations are active, by who lobbies. Whom they lobby is known for too few to show."""
    rows = db.rows("lobbying_by_type", {"level": "ontario"}) if db.has("core.lobbying_registrations") else []
    if not rows:
        return None
    day = max(row["newest_change"] for row in rows)
    block = ranked(
        [bar(LOBBYISTS[row["lobbyist_type"]], row["registrations"]) for row in rows],
        "count",
        f"{day:%B} {day.day}, {day.year}",
        [db.ref(LOBBYING, day, money=False)],
    )
    return titled(block, say.lobbyists(block))


def missing():
    """The rows of the access log about the money and lobbying this page would show."""
    return [
        row for row in access_issues() or [] if any(word in row["source"].lower() for word in WANTED)
    ] or None


# --- Numbers and cautions ------------------------------------------------------------------------------


def stats(db, rows, year, kinds, credit):
    result = []
    if year:
        before = total_of(rows, year - 1)
        result.append(
            stat(
                "parties",
                "Contributions to federal parties",
                cad(total_of(rows, year)),
                "cad",
                str(year),
                ref(db, rows, year),
                cad(before) or None,
                str(year - 1),
            )
        )
        points = {line["key"]: dict(line["points"]) for line in (kinds or {"nominal": []})["nominal"]}.get(
            "riding_association", {}
        )
        if value := points.get(iso(day_of(year))):
            result.append(
                stat(
                    "riding_associations",
                    "Contributions to riding associations",
                    value,
                    "cad",
                    str(year),
                    db.ref(DONATIONS, date(year, 12, 31)),
                    points.get(iso(day_of(year - 1))),
                    str(year - 1),
                )
            )
    known = [
        (day, value)
        for day, value in (credit["nominal"][0]["points"] if credit else [])
        if value is not None and (not credit["partial_after"] or day < credit["partial_after"])
    ]
    if known:
        start = date.fromisoformat(known[-1][0])
        result.append(
            stat(
                "tax_credit",
                "Estimated cost of the federal tax credit",
                known[-1][1],
                "cad",
                year_label(start),
                db.ref(TAX_CREDIT, year_end(start)),
                known[-2][1] if len(known) > 1 else None,
                known[-2][0][:4] if len(known) > 1 else None,
            )
        )
    return result


def notes(db, rows, year):
    return [
        note(
            "Contributions are private money",
            "People give them; governments do not. They are not public spending and are not added to any. The public cost is in a section of its "
            "own, counted in other ways, and those ways cannot be added up either.",
        ),
        note(
            "No donor is named here",
            "Elections Canada publishes who gave. This site shows only who received, how much, and what kind of donor gave it. A figure that "
            f"rests on fewer than {_word(FEWEST_CONTRIBUTIONS)} contributions is not shown by itself.",
        ),
        note(
            "A contribution shows nothing about why it was given",
            "The records say who received money, when and how much. They do not say what the donor hoped for, or that anything followed.",
        ),
        note(
            "Before 2004 riding associations did not report",
            "What they passed to candidates is counted under other organizations in those years.",
            "donors_to_candidates",
        ),
        note(
            "Only counts so far",
            "What each registration is about and which ministries it names were read for few of them, so they are not shown. A registration is "
            "not a meeting.",
            "lobbying",
        ),
    ]


def _word(number):
    return {3: "three", 4: "four", 5: "five", 10: "ten"}.get(number, str(number))
