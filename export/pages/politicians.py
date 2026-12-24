"""politicians.json"""

import re
import statistics
from datetime import date

from export import headlines as say
from export.common import (
    breaks,
    cad,
    iso,
    note,
    share,
    source_ref,
    stacked,
    stat,
    table,
    time_series,
    titled,
    year_after,
    year_end,
    year_label,
)
from export.config import DISSENT_ROWS, LEVELS, MAYOR, PARTY_NAMES
from export.sources import SOURCES

EXPENSES = "parliament.commons_expenses"
PAY = "parliament.politician_pay"
CATEGORIES = [
    ("staff_salaries", "Staff salaries"),
    ("travel", "Travel"),
    ("contracts", "Contracts"),
    ("hospitality", "Hospitality"),
]
ROLES = {
    "mp": "Member of Parliament",
    "mpp": "Member of Provincial Parliament",
    "councillor": "City councillor",
    "mayor": "Mayor",
    "nsicop_chair_additional": "Chair, National Security and Intelligence Committee",
    "nsicop_member_additional": "Member, National Security and Intelligence Committee",
}
ORDINAL = {1: "st", 2: "nd", 3: "rd"}
ROLE_ORDER = ["minister", "mp", "senator", "mpp", "mayor", "councillor"]


def politicians(db):
    pay = {row["role"]: row for row in db.rows("pay_rates")} if db.has("raw.politician_pay") else {}
    db.setup("votes")
    sessions = db.rows("spending_votes_count")
    quarters = {}
    for row in db.rows("commons_expenses_by_quarter"):
        quarters.setdefault(row["period_start"], {})[row["category"]] = row["amount"]
    members = people(db, pay, quarters)
    spread = expense_spread(members)
    db.setup("party_sides")
    return {
        "answer": spread[0]["measures"][0]["headline"] if spread else None,
        "stats": stats(db, pay, quarters, sessions),
        "expense_spread": spread,
        "party_agreement": party_agreement(db),
        "dissent": dissent(db),
        "council_division": council_division(db),
        "expenses_over_time": expenses_over_time(quarters),
        "people": members,
        "votes": votes(db),
        "scorecards": scorecards(db, sessions),
        "bills": bills(db),
        "pay_rates": pay_rates(pay),
        "mp_pay_history": mp_pay_history(db),
        "ontario_pay_rules": ontario_pay_rules(db),
        "council_expenses": council_expenses(db),
        "officials_expenses": officials_expenses(db),
        "notes": NOTES,
    }


def expense_years(quarters):
    """Complete fiscal years: {April 1: total of all categories}."""
    years = {}
    for day, amounts in quarters.items():
        start = date(day.year if day.month >= 4 else day.year - 1, 4, 1)
        years.setdefault(start, []).append(sum(amounts.values()))
    return {start: sum(totals) for start, totals in years.items() if len(totals) == 4}


def quarter_end(day):
    return date(day.year, day.month + 2, {3: 31, 6: 30, 9: 30, 12: 31}[day.month + 2])


def pay_ref(row, caveat=None):
    return {**source_ref(PAY, None, caveat), "url": row["source_url"]}


def stats(db, pay, quarters, sessions):
    result = []
    for role, words in (
        ("mp", "Base pay of an MP"),
        ("mpp", "Base pay of an MPP"),
        ("councillor", "Pay of a Toronto councillor"),
    ):
        if role in pay:
            row = pay[role]
            result.append(
                stat(
                    f"{role}_pay",
                    words,
                    cad(row["annual_salary"]),
                    "cad",
                    f"{'Announced for' if role == 'mpp' else 'From'} {row['effective_date']:%B} {row['effective_date'].year}",
                    pay_ref(row),
                )
            )
    years = expense_years(quarters)
    if years:
        now = max(years)
        before = year_after(now, -1)
        result.append(
            stat(
                "mp_expenses",
                "Office expenses of all MPs",
                cad(years[now]),
                "cad",
                year_label(now),
                source_ref(EXPENSES, year_end(now)),
                cad(years.get(before)),
                year_label(before),
            )
        )
    federal = [row for row in sessions if row["level"] == "federal"]
    if federal:
        row = federal[0]
        result.append(
            stat(
                "spending_votes",
                "House of Commons votes on money measures",
                row["spending_votes"],
                "count",
                f"{session_name(row['session'])}, of {row['votes']:,} recorded votes",
                source_ref("parliament.votes", row["last_vote"]),
            )
        )
    return result


def expenses_over_time(quarters):
    lines = [
        (key, words, {day: amounts.get(key) for day, amounts in quarters.items()})
        for key, words in CATEGORIES
    ]
    if not quarters:
        return None
    block = stacked(
        lines,
        "quarter",
        [
            source_ref(
                EXPENSES,
                quarter_end(max(quarters)),
                "“Staff salaries” pays members' employees, never the members. January to March is high every year because of year-end payments.",
            )
        ],
    )
    return titled(block, say.shares(block, "MPs' office expenses"))


# What each group's figures contain, in the order the switch shows them. The groups report
# different things, so each has its own panel and scale: (role, words, {field: words}).
SPREADS = [
    (
        "mp",
        "MPs",
        {
            "total_expenses": "Total office expenses",
            "travel": "Travel expenses",
            "staff_salaries": "Staff salaries",
        },
    ),
    (
        "senator",
        "senators",
        {"total_expenses": "Total expenses", "travel": "Travel expenses", "office_other": "Office expenses"},
    ),
    (
        "mpp",
        "MPPs",
        {
            "total_expenses": "Travel and hospitality claims",
            "travel": "Travel expenses",
            "hospitality": "Hospitality claims",
        },
    ),
]
SPREAD_SOURCES = {
    "mp": EXPENSES,
    "senator": "legislatures.senate_expenses",
    "mpp": "legislatures.mpp_expenses",
}


def expense_spread(members):
    """Median and middle 80% of each group's expenses: how members compare, without ranking them."""
    if not members:
        return None
    result = []
    for role, words, fields in SPREADS:
        found = [row for row in members["rows"] if row["role"] == role]
        measures = []
        for field, label in fields.items():
            values = sorted(row[field] for row in found if row[field] is not None)
            if len(values) < 10:  # too few to speak of a middle 80%
                continue
            tenths = statistics.quantiles(values, n=10, method="inclusive")
            measure = {
                "key": field,
                "label": label,
                "members": len(values),
                "median": cad(statistics.median(values)),
                "low": cad(tenths[0]),
                "high": cad(tenths[-1]),
            }
            measures.append({**measure, "headline": say.spread(measure, words, found[0]["period_label"])})
        if measures:
            name = SOURCES[SPREAD_SOURCES[role]]["name"]
            result.append(
                {
                    "role": role,
                    "label": words[0].upper() + words[1:],
                    "period_label": found[0]["period_label"],
                    "measures": measures,
                    "sources": [ref for ref in members["sources"] if ref["name"] == name],
                }
            )
    return result or None


def parliament_name(number):
    return f"{ordinal(number)} Parliament"


BALLOT_SOURCES = {"federal": "parliament.ballots", "ontario": "legislatures.ola_votes"}


def party(published):
    name, short = PARTY_NAMES.get(published, (published, published))
    return {"key": published, "name": name, "short": short}


def party_agreement(db):
    """Per Parliament, how often each pair of parties' majorities took the same side."""
    grids = {}
    for row in db.rows("party_sizes"):
        grid = grids.setdefault((row["level"], row["parliament"]), {"votes": row["votes"], "parties": []})
        grid["parties"].append(party(row["party"]))
    pairs = {}
    for row in db.rows("party_agreement"):
        pairs.setdefault((row["level"], row["parliament"]), []).append(
            {"a": row["a"], "b": row["b"], "share": share(row["same"], row["votes"]), "votes": row["votes"]}
        )
    result = []
    for (level, parliament), grid in grids.items():
        if (level, parliament) not in pairs:
            continue
        block = {
            "headline": None,
            "level": level,
            "period_label": parliament_name(parliament),
            "votes": grid["votes"],
            "parties": grid["parties"],
            "pairs": pairs[level, parliament],
            "sources": [
                source_ref(
                    BALLOT_SOURCES[level],
                    None,
                    "Recorded votes only; most routine business passes without one. A party's side is the one most of its voting "
                    "members took, which for a party with one or two members is simply their vote. Ties and independents are left out.",
                )
            ],
        }
        result.append(titled(block, say.party_grid(block)))
    return result or None


def dissent(db):
    rows = db.rows("dissent", {"keep": DISSENT_ROWS})
    if not rows:
        return None
    totals = {
        (row["level"], row["parliament"]): (
            row["all_dissenters"],
            row["all_ballots"],
            row["votes_with_dissent"],
        )
        for row in rows
    }
    levels = [level for level in LEVELS if any(row["level"] == level for row in rows)]
    refs = []
    for level in levels:
        words = " ".join(
            f"{parliament_name(parliament)}: {against:,} of {ballots:,} ballots went against the member's own party."
            for (found, parliament), (against, ballots, _) in totals.items()
            if found == level
        )
        refs.append(source_ref(BALLOT_SOURCES[level], None, words))
    return table(
        [
            {
                "level": row["level"],
                "period_label": parliament_name(row["parliament"]),
                "vote_date": iso(row["vote_date"]),
                "subject": row["subject"],
                "bill_number": row["bill_number"],
                "dissenters": row["dissenters"],
                "party_ballots": row["party_ballots"],
                "by_party": ", ".join(
                    f"{party(item['party'])['name']} {item['n']}" for item in row["parties"]
                ),
                "url": vote_url(row),
            }
            for row in rows
        ],
        refs,
        sum(total[2] for total in totals.values()),
    )


def council_division(db):
    """Toronto has no parties; what can be said is how often council agreed."""
    rows = db.rows("council_division")
    if not rows:
        return None
    block = {
        "headline": None,
        "rows": [
            {
                "term": row["session"].replace("-", "–"),
                "votes": row["votes"],
                "unanimous": share(row["unanimous"], row["votes"]),
                "lopsided": share(row["lopsided"], row["votes"]),
                "divided": share(row["divided"], row["votes"]),
            }
            for row in rows
        ],
        "sources": [
            source_ref(
                "toronto.council_votes",
                None,
                "City Council votes only, grouped by term because most votes before November 2022 have no date. Absent members are "
                "not counted.",
            )
        ],
    }
    return titled(block, say.council(block))


def people(db, pay, quarters):
    rows, refs = [], []
    years = expense_years(quarters)
    if years:
        start = max(years)
        for row in db.rows("commons_expenses_by_member", {"first": start, "last": year_end(start)}):
            rows.append(
                {
                    "level": "federal",
                    "name": row["name"],
                    "role": "mp",
                    "party": row["party"],
                    "district": row["district"],
                    "period_label": year_label(start),
                    "pay": cad(pay["mp"]["annual_salary"]) if "mp" in pay else None,
                    **{
                        key: cad(row[key]) for key in ("staff_salaries", "travel", "hospitality", "contracts")
                    },
                    "office_other": None,
                    "total_expenses": cad(row["total"]),
                }
            )
        refs.append(
            source_ref(
                EXPENSES,
                year_end(start),
                "Sitting members are those whose office paid staff in the newest quarter. “Own pay” is the "
                "base rate; ministers, party leaders and others get more, listed under pay rates.",
            )
        )
    add_senators(db, rows, refs)
    add_mpps(db, pay, rows, refs)
    mayor = current_mayor(db)
    for name in [row["person_name"] for row in db.rows("council_current")]:
        role = "mayor" if name == mayor else "councillor"
        rate = pay.get(role)
        rows.append(
            {
                "level": "toronto",
                "name": name,
                "role": role,
                "party": None,
                "district": None,
                "period_label": str(rate["effective_date"].year) if rate else "",
                "pay": cad(rate["annual_salary"]) if rate else None,
                **dict.fromkeys(
                    ["staff_salaries", "travel", "hospitality", "contracts", "office_other", "total_expenses"]
                ),
            }
        )
    if any(row["level"] == "toronto" for row in rows):
        refs.append(
            source_ref(
                "toronto.council_votes",
                None,
                "Council members in the newest term. The City's expense files stop in 2022, so their current "
                "expenses are not known; older years are in the council expenses table.",
            )
        )
    if pay:
        refs.append(pay_ref(pay.get("mp") or next(iter(pay.values()))))
    # By name: a list sorted by dollars would read as a ranking of people.
    rows.sort(key=lambda row: (LEVELS.index(row["level"]), ROLE_ORDER.index(row["role"]), row["name"]))
    return table(rows, refs)


def current_mayor(db):
    """Council votes do not say who the mayor is; the list of governments does."""
    if not db.has("core.governments"):
        return MAYOR
    found = [row["leader"] for row in db.rows("governments") if row["level"] == "toronto" and row["leader"]]
    return found[-1] if found else MAYOR


def add_senators(db, rows, refs):
    newest = db.rows("senate_quarters")[0]["newest"]
    if not newest:
        return
    # The newest fiscal year whose four quarters are all published.
    start = date(newest.year - 1, 4, 1)
    rate = db.rows("senator_pay")[0]["annual_amount"] if db.has("raw.politician_pay_history") else None
    for row in db.rows("senator_expenses", {"first": start, "last": year_end(start)}):
        rows.append(
            {
                "level": "federal",
                "name": row["name"],
                "role": "senator",
                "party": None,
                "district": None,
                "period_label": year_label(start),
                "pay": cad(rate),
                "staff_salaries": None,
                "travel": cad(row["travel"]),
                "hospitality": cad(row["hospitality"]),
                "contracts": None,
                "office_other": cad(row["office_other"]),
                "total_expenses": cad(row["total"]),
            }
        )
    refs.append(source_ref("legislatures.senate_expenses", year_end(start)))


def add_mpps(db, pay, rows, refs):
    month = db.rows("mpp_expenses_through")[0]["month"]
    if not month:
        return
    start = date(month.year - (1 if month.month >= 3 else 2), 4, 1)
    members = db.rows(
        "mpp_expenses",
        {
            "first": start,
            "last": year_end(start),
            "newest_quarter": date(month.year, max(1, month.month - 2), 1),
        },
    )
    for row in members:
        rows.append(
            {
                "level": "ontario",
                "name": row["name"],
                "role": "mpp",
                "party": row["party"],
                "district": row["district"],
                "period_label": year_label(start),
                "pay": cad(pay["mpp"]["annual_salary"]) if "mpp" in pay else None,
                "staff_salaries": None,
                "travel": cad(row["travel"]),
                "hospitality": cad(row["hospitality"]),
                "contracts": None,
                "office_other": None,
                "total_expenses": cad(row["total"]),
            }
        )
    refs.append(
        source_ref(
            "legislatures.mpp_expenses",
            year_end(start),
            f"{SOURCES['legislatures.mpp_expenses']['caveat']} Pay is the rate announced for "
            "February 2025; by law it follows the federal rate, so the current rate is probably higher.",
        )
    )


OUTCOMES = {"became_law", "rejected", "in_progress", "ended_with_session"}


def bills(db):
    rows = db.rows("bills")
    if not rows:
        return None
    refs = []
    if any(row["level"] == "federal" for row in rows):
        refs.append(
            source_ref(
                "parliament.bills",
                None,
                "The file does not name sponsors. A bill that had not passed when its session ended went no "
                "further; its status shows where it stopped.",
            )
        )
    if any(row["level"] == "ontario" for row in rows):
        refs.append(source_ref("legislatures.ola_bills"))
    return table(
        [
            {
                "level": row["level"],
                "session": session_name(row["session"]),
                "number": row["number"],
                "title": row["title"],
                "bill_type": row["bill_type"],
                "sponsor": row["sponsor"],
                "status": row["status"],
                "outcome": row["outcome"],
                "introduced_date": iso(row["introduced_date"]),
                "latest_date": iso(row["latest_date"]),
            }
            for row in rows
        ],
        refs,
        rows[0]["total_rows"],
    )


def mp_pay_history(db):
    """Base pay as paid, and in constant dollars. Not per person, so both are plain series."""
    if not db.has("raw.politician_pay_history") or not db.deflator.base_year:
        return None
    rates = {date(row["year"], 1, 1): row["rate"] for row in db.rows("mp_pay_history")}
    if not rates:
        return None
    real = {}
    for start, rate in rates.items():
        factor = db.deflator.factor("federal", start, date(start.year, 12, 31))
        real[start] = rate * factor if factor else None
    source = "legislatures.politician_pay_history"
    block = time_series(
        [
            ("constant", f"In {db.deflator.base_year} dollars", "federal", real),
            ("as_paid", "As paid at the time", "federal", rates),
        ],
        "year",
        "cad",
        [
            source_ref(
                source,
                None,
                "The rate in force on July 1 of each year. Until 2000, members also received a tax-free expense "
                "allowance on top. It ended in 2001, when base pay nearly doubled, so that jump overstates the change. Before 1954 pay depended on sitting days.",
            )
        ],
        events=breaks(source),
    )
    return titled(block, say.pay_trend(block))


def ontario_pay_rules(db):
    if not db.has("raw.ontario_pay_rules"):
        return None
    links = {
        "Legislative Assembly Act": "https://www.ontario.ca/laws/statute/90l10",
        "Executive Council Act": "https://www.ontario.ca/laws/statute/90e25",
    }
    rows = [
        {
            "position": row["position"][:1].upper() + row["position"][1:],
            "kind": row["kind"],
            "percent": share(row["percent"], 100),
            "percent_of": row["percent_of"],
            "section": f"{row['act']}, {row['section']}",
            "url": links.get(row["act"]),
        }
        for row in db.rows("ontario_pay_rules")
    ]
    return table(
        rows,
        [
            {
                "name": "Ontario, Legislative Assembly Act and Executive Council Act",
                "url": links["Legislative Assembly Act"],
                "as_of": None,
                "caveat": "The law sets percentages, not dollars, and we found no published table of the resulting amounts.",
            }
        ],
    )


def votes(db):
    rows = db.rows("votes_shown")
    if not rows:
        return None
    newest = {}
    for row in rows:
        newest.setdefault(row["level"], row["vote_date"])
    return table(
        [
            {
                "level": row["level"],
                "vote_id": row["vote_id"],
                "vote_date": iso(row["vote_date"]),
                "body": row["body"],
                "subject": row["subject"],
                "bill_number": row["bill_number"],
                "result": row["result"],
                "yeas": row["yeas"],
                "nays": row["nays"],
                "is_spending": row["is_spending"],
                "url": vote_url(row),
            }
            for row in rows
        ],
        [
            source_ref(
                "parliament.votes",
                newest.get("federal"),
                "“Spending vote” marks votes that decide a budget, tax or spending measure. Votes on amendments and time limits are not marked.",
            ),
            *([source_ref("legislatures.ola_votes", newest["ontario"])] if "ontario" in newest else []),
            source_ref("toronto.council_votes", newest.get("toronto")),
        ],
        rows[0]["total_rows"],
    )


def vote_url(row):
    if row["level"] == "federal":
        match = re.fullmatch(r"(\d+)-(\d+)/(\d+)", row["vote_id"])
        return (
            "https://www.ourcommons.ca/members/en/votes/{}/{}/{}".format(*match.groups()) if match else None
        )
    if row["level"] != "toronto":
        return None
    return (
        f"https://secure.toronto.ca/council/agenda-item.do?item={row['agenda_item']}"
        if row["agenda_item"]
        else None
    )


def session_name(session):
    if not re.fullmatch(r"\d+-\d+", session):
        return session
    parliament, number = (int(part) for part in session.split("-"))

    return f"{parliament_name(parliament)}, {ordinal(number)} session"


def ordinal(number):
    return f"{number}{'th' if number % 100 in (11, 12, 13) else ORDINAL.get(number % 10, 'th')}"


def scorecards(db, sessions):
    rows, refs = [], []
    found = db.rows("scorecards_legislatures")
    for row in found:
        rows.append(
            {
                "level": row["level"],
                "name": row["person_name"],
                "party": row["party"],
                "period_label": session_name(row["session"]),
                "eligible_votes": row["eligible"],
                "participation": share(row["cast_votes"], row["eligible"]),
                "party_agreement": share(row["with_party"], row["party_votes"])
                if row["party_votes"]
                else None,
                "majority_agreement": share(row["with_majority"], row["decided_votes"])
                if row["level"] == "ontario" and row["decided_votes"]
                else None,
                "spending_yes": row["spending_yes"],
                "spending_no": row["spending_no"],
            }
        )
    federal = [s for s in sessions if s["level"] == "federal"]
    if federal and any(row["level"] == "federal" for row in found):
        partial = [
            f"{session_name(s['session'])}: {s['with_ballots']:,} of {s['votes']:,} votes"
            for s in federal
            if 0 < s["with_ballots"] < s["votes"]
        ]
        refs.append(
            source_ref(
                "parliament.ballots",
                federal[0]["last_vote"],
                " ".join(
                    [
                        "The House does not record absences, so a vote with no yes or no from a member counts as not taking part. Members can be away for "
                        "good reasons, paired members agree not to vote, and the Speaker votes only to break a tie. Members who changed party are compared "
                        "with the party they sat with at the time. No party figure is given for independents, or for parties with fewer than three members voting.",
                        *(
                            [f"Individual votes are only partly loaded for the {'; '.join(partial)}."]
                            if partial
                            else []
                        ),
                    ]
                ),
            )
        )
    if any(row["level"] == "ontario" for row in found):
        refs.append(
            source_ref(
                "legislatures.ola_votes",
                None,
                "Participation and voting with the party are worked out the same way as for the House of Commons. The "
                "Speaker does not normally vote, and presiding members may miss votes.",
            )
        )
        refs.append(source_ref("legislatures.ola_members"))
    council = db.rows("scorecards_council")
    for row in council:
        rows.append(
            {
                "level": "toronto",
                "name": row["person_name"],
                "party": None,
                "period_label": f"{row['session'].replace('-', '–')} council",
                "eligible_votes": row["eligible"],
                "participation": share(row["cast_votes"], row["eligible"]) if row["eligible"] else None,
                "party_agreement": None,
                "majority_agreement": share(row["with_majority"], row["decided_votes"])
                if row["decided_votes"]
                else None,
                "spending_yes": row["spending_yes"],
                "spending_no": row["spending_no"],
            }
        )
    if council:
        refs.append(
            source_ref(
                "toronto.council_votes",
                None,
                "City Council votes only, by term, because most votes before November 2022 have no date. "
                "Declared conflicts of interest are not counted as missed votes.",
            )
        )
    return table(rows, refs)


def pay_rates(pay):
    def words(role):
        if role in ROLES:
            text = ROLES[role]
        else:
            text = (
                re.sub(r"_additional$", "", role)
                .replace("_other", ", other recognized party")
                .replace("_", " ")
                .capitalize()
            )
        return f"{text} (on top of MP pay)" if role.endswith("_additional") else text

    rows = [
        {
            "level": row["level"],
            "role": words(role),
            "annual_salary": cad(row["annual_salary"]),
            "effective_date": iso(row["effective_date"]),
            "note": row["note"],
            "url": row["source_url"],
        }
        for role, row in pay.items()
    ]
    return table(rows, [pay_ref(next(iter(pay.values())))]) if rows else None


def council_expenses(db):
    rows = db.rows("council_expenses")
    if not rows:
        return None
    rows.sort(key=lambda row: (-row["year"], row["name"], row["category"]))  # not a ranking
    return table(
        [
            {key: row[key] for key in ("name", "district", "year", "period_label", "category")}
            | {"amount": cad(row["amount"])}
            for row in rows
        ],
        [
            source_ref("toronto.council_travel"),
            source_ref(
                "toronto.office_expenses",
                None,
                "Published as data for 2008 to March 2016 only. The 2013 file does not name councillors. Ward numbers changed in 2018.",
            ),
        ],
    )


def officials_expenses(db):
    rows = db.rows("officials_expenses")
    if not rows:
        return None
    # Trips are published weeks late, and a few are dated ahead, so no single "as of" fits.
    refs = [source_ref("parliament.travel_expenses"), source_ref("parliament.hospitality_expenses")]
    return table(
        [
            {
                "fiscal_year": year_label(date(row["start_year"], 4, 1)),
                "organization": row["organization"],
                "role": row["role"],
                "travel": cad(row["travel"]),
                "hospitality": cad(row["hospitality"]),
                "claims": row["claims"],
            }
            for row in rows
        ],
        refs,
        rows[0]["total_rows"],
    )


NOTES = [
    note(
        "Pay and office expenses are different things",
        "A member's own pay is set by law and is the same for every member in the same role. Office "
        "expenses pay for staff, travel and an office, from a budget each member gets. “Salaries” in the House of Commons data is staff pay.",
    ),
    note(
        "Distance matters",
        "Members who represent large or remote ridings spend more on travel. High travel costs alone say little.",
        "expense_spread",
    ),
    note(
        "Members, senators and MPPs cannot be compared",
        "MPs' figures include their staff's pay. Senators' and MPPs' figures do not, because it is not "
        "published for them. MPPs' figures cover only travel, lodging, meals and hospitality.",
        "expense_spread",
    ),
    note(
        "A missed vote has many possible reasons",
        "Illness, parental leave, government travel and committee work all count as not voting here.",
        "scorecards",
    ),
]
