"""What members bought for their offices and what they declared: for politicians.json and the files in politicians/.

The lines behind the quarterly expense totals of MPs and senators, the declarations in the federal ethics
registry, and the travel and meal claims of Ontario's ministries. Long lists, and everything about one
member, are in files of their own.

Three rules (DESIGN.md, section 3.5): only people elected or in cabinet are named; whoever gave them
something or was paid is named only if it is an organization (export/private.py); and no list of
people is in order of money.
"""

import statistics
import unicodedata
from collections import defaultdict
from datetime import date

from export import headlines as say
from export.common import (
    bar,
    basis_block,
    cad,
    iso,
    note,
    period_end,
    period_words,
    ranked,
    share,
    slug,
    stacked,
    table,
    time_series,
    titled,
    whole,
    year_end,
    year_label,
)
from export.config import CABINET_ROLES, LARGEST_PURCHASES, MEMBER_LINES, OFFICES, PURCHASES
from export.private import known_names, organization
from export.sources import BASES

COMMONS_LINES = "parliament.commons_expense_details"
SENATE_LINES = "legislatures.senate_expense_details"
SENATE_CONTRACTS = "legislatures.senate_contracts"
ETHICS = "disclosures.federal_ethics"
CLAIMS = "disclosures.ontario_expenses"
LINES_OF = {"mp": COMMONS_LINES, "senator": SENATE_LINES}

# A quarter whose lines add up to less than this much of its published total is not shown as a figure.
ENOUGH = 0.95
KIND_WORDS = {
    "gift": "Gifts",
    "sponsored_travel": "Trips paid by someone else",
    "recusal": "Stepping aside from a decision",
    "agreed_measure": "Measures agreed to avoid a conflict",
    "travel": "Flights on private or chartered aircraft",
}
CLAIMANTS = (
    ("ministers", "Ministers", ("minister",)),
    ("assistants", "Parliamentary assistants", ("parliamentary_assistant",)),
    ("staff", "Ministers’ and assistants’ staff", ("staff", "other")),
    ("officials", "Senior public servants", ("official",)),
)
# Columns read from the tables of lines, for a database that has only one of them.
NO_COMMONS = {
    "DOUBLE": ("amount",),
    "DATE": ("start_date",),
    "VARCHAR": ("quarter", "person_name", "kind", "description", "supplier"),
}
NO_SENATE = {
    "DOUBLE": ("amount", "original_contract_value", "current_contract_value"),
    "VARCHAR": (
        "quarter", "person_name", "person_group", "kind", "purpose", "provider", "start_date", "contract_period",
    ),
}  # fmt: skip
NO_ADMINISTRATION = {
    "DOUBLE": ("original_value", "current_value"),
    "DATE": ("period_start",),
    "VARCHAR": ("subject", "vendor", "contract_period"),
}


def cases(rules, column):
    """SQL that sorts rows by the first pattern that fits. The rules are config.PURCHASES or OFFICES."""
    whens = []
    for key, _, *kinds, pattern in rules:
        tests = [f"kind IN ({', '.join(repr(kind) for kind in kinds[0])})"] if kinds else []
        if pattern:
            tests.append(f"regexp_matches(coalesce({column}, ''), $${pattern}$$, 'i')")
        whens.append(f"WHEN {' AND '.join(tests) or 'true'} THEN '{key}'")
    return f"CASE {' '.join(whens)} END"


def table_or_none(db, name, columns):
    """A table's name, or a stand-in without rows when it is not loaded."""
    if db.has(name):
        return name
    nulls = ", ".join(f"NULL::{kind} AS {name}" for kind, names in columns.items() for name in names)
    return f"(SELECT {nulls} WHERE false)"


def prepare_purchases(db):
    """Make office_purchases. False when no lines are loaded. Use db.once(...)."""
    if not db.has("raw.commons_expense_details") and not db.has("raw.senate_expense_details"):
        return False
    db.con.execute(
        db.sql(
            "setup_office_purchases",
            commons=table_or_none(db, "raw.commons_expense_details", NO_COMMONS),
            senate=table_or_none(db, "raw.senate_expense_details", NO_SENATE),
            purchase=cases(PURCHASES, "purpose"),
        )
    )
    return True


def prepare_declarations(db):
    """Make declarations. False when they are not loaded, or the lists that say who was elected are not."""
    if not all(db.has(name) for name in ("core.ethics_disclosures", "core.member_terms", "core.governments")):
        return False
    db.con.execute(db.sql("setup_declarations", cabinet=CABINET_ROLES))
    return True


# --- Lines of expense reports -------------------------------------------------------------


def coverage(db):
    """{(role, kind): {quarter: (lines, published total)}}. Use db.once(...)."""
    found = defaultdict(dict)
    if db.once(prepare_purchases):
        for row in db.rows("facts_purchases"):
            found[row["role"], row["kind"]][row["period_start"]] = (row["lines"], row["total"])
    return dict(found)


def is_short(db, role, kind, quarter):
    """True when much of a quarter's report is missing."""
    lines, total = db.once(coverage).get((role, kind), {}).get(quarter, (0, 0))
    return bool(total) and lines < ENOUGH * total


def complete_years(db, role):
    """First days of the fiscal years with all four quarters of a chamber's reports."""
    quarters = {day for (found, _), days in db.once(coverage).items() if found == role for day in days}
    years = defaultdict(int)
    for day in quarters:
        years[date(day.year if day.month >= 4 else day.year - 1, 4, 1)] += 1
    return sorted(start for start, count in years.items() if count == 4)


def short_quarters(db, start, kinds):
    """True when a report of one of these kinds is missing from a fiscal year. MPs only."""
    quarters = [date(start.year + (month < 4), month, 1) for month in (4, 7, 10, 1)]
    return any(is_short(db, "mp", kind, day) for kind in kinds for day in quarters)


def purchases(db, role, subject):
    """What one chamber's members spent the newest complete year on."""
    years = complete_years(db, role)
    if not years:
        return None
    start = years[-1]
    words = {key: label for key, label, *_ in PURCHASES}
    rows = db.rows("purchases_by_year", {"role": role, "year": start.year})
    if not rows:
        return None
    block = ranked(
        [
            bar(words[row["kind_of_purchase"]], cad(row["amount"]), remark=f"{row['lines']:,} lines")
            for row in rows
            if row["amount"] > 0
        ],
        "cad",
        year_label(start),
        [db.ref(LINES_OF[role], year_end(start))],
    )
    if block:
        block["wholes"] = [whole(sum(row["value"] for row in block["rows"]), year_label(start))]
    return titled(block, say.top_share(block, subject))


def purchases_over_time(db):
    """MPs' lines by kind of purchase and quarter, with a gap where a report is missing."""
    amounts = defaultdict(dict)
    for row in db.rows("purchases_by_quarter"):
        amounts[row["kind_of_purchase"]][row["period_start"]] = row["amount"]
    lines = [
        (
            key,
            label,
            "federal",
            {
                day: None if any(is_short(db, "mp", kind, day) for kind in kinds) else amount
                for day, amount in amounts[key].items()
            },
        )
        for key, label, kinds, _ in PURCHASES
        if key in amounts
    ]
    block = time_series(
        lines,
        "quarter",
        "cad",
        [
            db.ref(
                COMMONS_LINES,
                period_end(max(day for days in amounts.values() for day in days), "quarter"),
                extra="January to March is high every year because of year-end payments.",
            )
        ],
    )
    return titled(block, say.purchases_trend(block))


# --- Declarations ---------------------------------------------------------------------------


def declarations_by_kind(db):
    """Declarations of MPs and ministers by kind and year: counts, never dollars."""
    rows = db.rows("declarations_by_year")
    totals = defaultdict(int)
    for row in rows:
        if year_end(date(row["year"], 1, 1)) <= db.last_day:  # the year under way is left out
            totals[row["year"]] += row["elected"]
    # The registry holds next to nothing from its first years, and does not say that it is complete for them.
    enough = statistics.median(totals.values()) / 4 if totals else 0
    first = min((year for year, count in totals.items() if count and count >= enough), default=None)
    if not first:
        return None
    last = max(totals)
    before = sum(count for year, count in totals.items() if year < first)
    counts = defaultdict(dict)
    for row in rows:
        if row["kind"] in KIND_WORDS:
            counts[row["kind"]][date(row["year"], 1, 1)] = row["elected"]
    every = [date(year, 1, 1) for year in range(first, last + 1)]
    block = time_series(
        [
            # A year without a declaration of this kind had none: the registry lists all of them.
            (kind, label, "federal", {day: counts[kind].get(day, 0) for day in every})
            for kind, label in KIND_WORDS.items()
            if kind in counts
        ],
        "year",
        "count",
        [
            db.ref(
                ETHICS,
                date(last, 12, 31),
                extra=f"The registry holds only {before:,} declarations from before {first}. We do not know if it is complete for those years, so "
                "they are not drawn."
                if before
                else "",
                money=False,
            )
        ],
    )
    return titled(block, say.declared(block))


def penalties_by_office(db):
    words = {key: label for key, label, _ in OFFICES}
    rows = db.rows("declarations_by_office", office=cases(OFFICES, "role"))
    if not rows:
        return None
    first, last = min(row["first_day"] for row in rows), max(row["last_day"] for row in rows)
    block = ranked(
        [
            bar(
                words[row["office"]],
                row["penalties"],
                remark=f"{_count(row['orders'], 'compliance order')}; penalties of ${row['amount'] or 0:,.0f} in all",
            )
            for row in rows
        ],
        "count",
        f"{first:%B} {first.year} to {last:%B} {last.year}",
        [
            db.ref(
                ETHICS,
                last,
                extra="How an office is sorted is our reading of its published title.",
                money=False,
            )
        ],
    )
    return titled(block, say.penalties(block, sum(row["orders"] for row in rows)))


def _count(number, noun):
    return f"{number:,} {noun}{'' if number == 1 else 's'}" if number else f"no {noun}s"


# --- Ontario's ministries --------------------------------------------------------------------


def claims(db):
    """Claims by ministry and role, of the fiscal years that are complete. Use db.once(...)."""
    rows = db.rows("ontario_government_expenses") if db.has("core.expenses") else []
    if not rows:
        return []
    first, last = min(row["first_day"] for row in rows), max(row["last_day"] for row in rows)
    # The list starts part way through its first year, and claims are published for months afterwards.
    return [
        row
        for row in rows
        if first <= date(row["start_year"], 4, 30) and date(row["start_year"] + 1, 3, 31) <= last
    ]


def ontario_claims(db):
    rows = db.once(claims)
    lines = []
    for key, label, roles in CLAIMANTS:
        years = defaultdict(float)
        for row in rows:
            years[date(row["start_year"], 4, 1)] += row["total"] if row["role"] in roles else 0
        lines.append((key, label, years))
    if not rows:
        return None
    newest = max(row["start_year"] for row in rows)
    block = stacked(lines, "year", [db.ref(CLAIMS, date(newest + 1, 3, 31))])
    return titled(block, say.shares(block, "Ontario ministries’ travel, meal and hospitality claims"))


def differences(db):
    """The ministries' claims beside what the legislature discloses for its members."""
    rows = db.once(claims)
    if not rows:
        return []
    start = date(max(row["start_year"] for row in rows), 4, 1)
    of_members = db.rows("ontario_claims_of_members", {"first": start, "last": year_end(start)})[0]["amount"]
    if not of_members:
        return []
    of_ministries = sum(row["total"] for row in rows if row["start_year"] == start.year)
    return [
        {
            "about": "ontario_claims",
            "level": "ontario",
            "subject": "Travel, meals and hospitality in Ontario politics",
            "rows": [
                {
                    "basis": basis_block(BASES[basis]),
                    "period_label": year_label(start),
                    "amount": cad(amount),
                    "share": None,
                    "here": basis == "ministry_claims",
                }
                for basis, amount in (("ministry_claims", of_ministries), ("expenses", of_members))
            ],
        }
    ]


# --- Files ------------------------------------------------------------------------------------


def key_of(name):
    """As the queries write name_key."""
    plain = unicodedata.normalize("NFD", name)
    return "".join(letter for letter in plain if not unicodedata.combining(letter)).lower()


def file_id(role, name):
    return f"{role}-{slug(key_of(name))}"


def sitting(db):
    """{(role, name key): name} of the MPs and senators in the newest quarter. Use db.once(...)."""
    any_year = {"first": date(1900, 4, 1), "last": date(9998, 3, 31)}
    found = {}
    for role, query in (("mp", "commons_expenses_by_member"), ("senator", "senator_expenses")):
        for row in db.rows(query, any_year) if db.has("core.expenses") else []:
            found[role, key_of(row["name"])] = row["name"]
    return found


def lines_ref(db, role):
    """The source of a chamber's lines, with the last day of its newest quarter."""
    quarters = [day for (found, _), days in db.once(coverage).items() if found == role for day in days]
    return db.ref(LINES_OF[role], period_end(max(quarters), "quarter") if quarters else None)


def purchase_row(row, known):
    return {
        "period_label": period_words(row["period_start"], "quarter"),
        "period_start": iso(row["period_start"]),
        "date": iso(row["day"]),
        "kind": row["kind"],
        "purpose": row["purpose"],
        "supplier": organization(row["supplier"], known),
        "amount": cad(row["amount"]),
    }


NOT_IN_TIME = "For a report or declaration not made in time"


def declaration_row(row, known):
    return {
        "disclosed_date": iso(row["disclosed_date"]),
        "kind": row["kind"],
        "given_by": organization(row["counterpart"], known),
        "place": row["place"],
        "start_date": iso(row["start_date"]),
        "end_date": iso(row["end_date"]),
        # Said in the row itself: a penalty beside a name must not read as one for a conflict of interest.
        "remark": "Forfeited"
        if row["forfeited"]
        else row["status"] or (NOT_IN_TIME if row["kind"] == "penalty" else None),
        "penalty": cad(row["value"]),
    }


def yearly_purchases(db):
    """{(role, name key): rows}: each complete year by kind of purchase, beside the middle member."""
    spent = defaultdict(dict)
    for row in db.rows("purchases_by_member"):
        spent[row["role"], row["start_year"], row["name_key"]][row["kind_of_purchase"]] = row
    now = db.once(sitting)
    result = defaultdict(list)
    for role in LINES_OF:
        for start in reversed(complete_years(db, role)):
            members = {
                name: found
                for (its_role, year, name), found in spent.items()
                if its_role == role and year == start.year and (role, name) in now
            }
            for key, label, kinds, _ in PURCHASES:
                if not any(key in found for found in members.values()):
                    continue
                amounts = [found[key]["amount"] if key in found else 0 for found in members.values()]
                middle = cad(statistics.median(amounts))
                missing = role == "mp" and short_quarters(db, start, kinds)
                for name, found in members.items():
                    row = found.get(key)
                    result[role, name].append(
                        {
                            "fiscal_year": year_label(start),
                            "purchase": label,
                            "amount": cad(row["amount"]) if row else 0,
                            "lines": row["lines"] if row else 0,
                            "middle": middle,
                            "is_incomplete": missing,
                        }
                    )
    return result


def record_files(db):
    """{path in politicians/: content}. Use db.once(record_files)."""
    files = {}
    known = db.once(known_names)
    now = db.once(sitting)
    largest, of_all, yearly = defaultdict(list), [], {}
    if db.once(prepare_purchases):
        yearly = yearly_purchases(db)
        for row in db.rows("purchases_largest", {"each": MEMBER_LINES, "overall": LARGEST_PURCHASES}):
            if row["place"] <= MEMBER_LINES and (row["role"], row["name_key"]) in now:
                largest[row["role"], row["name_key"]].append(row)
            if row["role"] == "mp" and row["place_of_all"] <= LARGEST_PURCHASES:
                of_all.append(row)
        files["largest_purchases"] = table(
            [{"name": row["name"], **purchase_row(row, known)} for row in of_all],
            [lines_ref(db, "mp")],
            db.rows("purchases_count", {"role": "mp"})[0]["lines"],
        )
    declared = defaultdict(list)
    if db.once(prepare_declarations):
        for row in db.rows("declarations_of_members"):
            declared[row["name_key"]].append(row)
        files["trips"] = table(
            [
                {
                    "name": row["name"],
                    "sponsor": organization(row["sponsor"], known),
                    "place": row["place"],
                    "start_date": iso(row["start_date"]),
                    "end_date": iso(row["end_date"]),
                    "disclosed_date": iso(row["disclosed_date"]),
                }
                for row in db.rows("ethics_sponsored_travel")
            ],
            [db.ref(ETHICS, money=False)],
        )
    files["ontario_ministries"] = ontario_ministries(db)
    files["ontario_ministers"] = ontario_ministers(db)
    files["senate_contracts"] = senate_contracts(db)
    for (role, key), name in now.items():
        rows = yearly.get((role, key), [])
        lines, declarations = largest.get((role, key), []), declared.get(key, []) if role == "mp" else []
        if rows or lines or declarations:
            ref = [lines_ref(db, role)]
            files[f"members/{file_id(role, name)}"] = {
                "name": name,
                "role": role,
                "purchases": table(rows, ref),
                "largest": table([purchase_row(row, known) for row in lines], ref),
                "declarations": table(
                    [declaration_row(row, known) for row in declarations], [db.ref(ETHICS, money=False)]
                ),
            }
    return {path: content for path, content in files.items() if content}


def ontario_ministries(db):
    return table(
        [
            {
                "fiscal_year": year_label(date(row["start_year"], 4, 1)),
                "organization": row["organization"],
                "role": row["role"],
                "travel": cad(row["travel"]),
                "hospitality": cad(row["hospitality"]),
                "other": cad(row["other"]),
                "total": cad(row["total"]),
            }
            for row in sorted(
                db.once(claims), key=lambda row: (-row["start_year"], row["organization"] or "", row["role"])
            )
        ],
        [db.ref(CLAIMS)],
    )


def ontario_ministers(db):
    """By year and name. Only people found among the members of the legislature."""
    rows = db.once(claims)
    if not rows or not db.has("core.member_terms"):
        return None
    years = {row["start_year"] for row in rows}
    period = {"first": date(min(years), 4, 1), "last": date(max(years) + 1, 3, 31)}
    found = db.rows("ontario_ministers_expenses", period)
    claimed = sum(row["total"] for row in rows if row["role"] in ("minister", "parliamentary_assistant"))
    named = share(sum(row["total"] for row in found), claimed)
    return table(
        [
            {
                "fiscal_year": year_label(date(row["start_year"], 4, 1)),
                "name": row["name"],
                "role": row["role"],
                "ministry": row["ministry"],
                "travel": cad(row["travel"]),
                "hospitality": cad(row["hospitality"]),
                "total": cad(row["total"]),
            }
            for row in found
        ],
        [
            db.ref(
                CLAIMS,
                extra=f"The names here hold {named:.0%} of what is published for ministers and parliamentary assistants. The rest is under "
                "names we could not find among the members, some of them staff listed with the title of a minister."
                if named and named < 1
                else "",
            )
        ],
    )


def senate_contracts(db):
    if not db.has("raw.senate_contracts"):
        return None
    rows = db.rows(
        "senate_contracts",
        administration=table_or_none(db, "raw.senate_contracts", NO_ADMINISTRATION),
        senate=table_or_none(db, "raw.senate_expense_details", NO_SENATE),
    )
    return table(
        [
            {
                "office": row["office"] or "Senate Administration",
                "supplier": organization(row["vendor"], db.once(known_names)),
                "subject": row["subject"],
                "contract_period": row["contract_period"],
                "original_value": cad(row["original_value"]),
                "current_value": cad(row["current_value"]),
                "last_listed": period_words(row["period_start"], "quarter"),
            }
            for row in rows
        ],
        [db.ref(SENATE_CONTRACTS)],
    )


# --- For the page -------------------------------------------------------------------------------


def link(db, people):
    """Adds to each person of the page's list the file about them, or null."""
    files = db.once(record_files)
    for row in people["rows"] if people else []:
        path = file_id(row["role"], row["name"])
        row["file"] = path if f"members/{path}" in files else None
    return people


def blocks(db):
    has_lines, has_declarations = db.once(prepare_purchases), db.once(prepare_declarations)
    files = db.once(record_files)
    return {
        "purchases": purchases(db, "mp", "what MPs’ offices spent on travel, hospitality and purchases")
        if has_lines
        else None,
        "purchases_over_time": purchases_over_time(db) if has_lines else None,
        "senate_purchases": purchases(db, "senator", "the trips and events senators itemized")
        if has_lines
        else None,
        "declarations_by_kind": declarations_by_kind(db) if has_declarations else None,
        "penalties_by_office": penalties_by_office(db) if has_declarations else None,
        "ontario_claims": ontario_claims(db),
        "record_lists": {
            name: len(files[name]["rows"]) if name in files else None
            for name in (
                "largest_purchases",
                "senate_contracts",
                "trips",
                "ontario_ministries",
                "ontario_ministers",
            )
        },
        "differences": differences(db),
    }


def notes(db):
    """Cautions with figures of their own, so worked out here and not written in politicians.py."""
    found = [
        note(
            "What MPs bought is part of their office expenses",
            "These are the lines behind travel, hospitality and contracts in the quarterly totals. Staff pay is not itemized.",
            "purchases",
        ),
        note(
            "Penalties here are for reports, not for gain",
            "Section 52 of the Conflict of Interest Act sets these penalties for not reporting to the commissioner, or not declaring in public, "
            "what the Act asks for in time, such as assets, gifts and job offers. They are not a finding that anyone gained from a conflict. An order "
            "asks an office-holder to do something the Act requires.",
            "penalties_by_office",
            source=(
                "Conflict of Interest Act, section 52, as passed",
                "https://www.parl.ca/documentviewer/en/39-1/bill/C-2/royal-assent/page-98",
            ),
        ),
        note(
            "Who is named",
            "Ministers and parliamentary assistants are named only if they are found among the members of the legislature. Staff and public "
            "servants are in the totals by ministry.",
            "ontario_claims",
        ),
    ]
    if db.once(prepare_declarations):
        rows = [row for row in db.rows("declarations_by_year") if row["year"] < db.last_day.year]
        year = max((row["year"] for row in rows), default=None)
        newest = [row for row in rows if row["year"] == year and row["kind"] in KIND_WORDS]
        gifts = next((row for row in newest if row["kind"] == "gift"), None)
        words = "Members and ministers have to declare gifts and trips worth more than a set amount. "
        if gifts and gifts["elected"]:
            words += (
                f"In {year}, {gifts['prime_minister'] / gifts['elected']:.0%} of the gifts were declared by the prime minister, who is given "
                "presents on official visits. "
            )
        others = sum(row["others"] for row in newest)
        if others:
            words += f"Staff and appointees made {others:,} more that year, which are not counted here."
        found.append(note("Declaring is following the rules", words.strip(), "declarations_by_kind"))
    return found
