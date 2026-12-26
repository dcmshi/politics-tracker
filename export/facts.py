"""What the cautions about a source say that only its data can tell: {placeholder: words}.

A caveat in export/sources.py names a placeholder; the function here works it out, so the
sentence changes with the data. One that has nothing to report gives "".
"""

from collections.abc import Callable
from datetime import date
from functools import partial

from export.common import counted, dollars, percent, period_words, year_label, year_ranges
from export.config import (
    CONTRACTS_FROM,
    DISCLOSED_ABOVE,
    DUPLICATE_MIN_VALUE,
    NAME_KINDS,
    SIGNAL_RULES,
)
from export.counts import central_contracts
from export.headlines import money


def possible_duplicates(db):
    """Every group of records that may be one agreement listed twice, the most repeated money first."""
    db.setup("possible_duplicates")
    return db.rows("possible_duplicates")


def repeated(db, kind, level):
    """(records beyond the first of each group, what they add up to) for "grants" or "contracts"."""
    groups = [row for row in db.once(possible_duplicates) if (row["kind"], row["level"]) == (kind, level)]
    return sum(row["records"] - 1 for row in groups), sum(row["repeated"] for row in groups)


def possible_duplicate_grants(db):
    """Federal grants only: Toronto's have no reference that could differ."""
    count, value = repeated(db, "grants", "federal")
    smaller = db.rows("facts_grants")[0]
    parts = []
    if count:
        parts.append(
            f"{counted(count, 'agreement')} of {dollars(DUPLICATE_MIN_VALUE)} or more, worth {money(value)}, with the department, recipient, "
            "start date and value of another under a different reference"
        )
    if smaller["repeats"]:
        parts.append(
            f"{counted(smaller['repeats'], 'smaller agreement')}, worth {money(smaller['value'])}, repeating another in every detail"
        )
    if not parts:
        return ""
    return (
        f"Counted, but possibly listed twice: {'; and '.join(parts)}. Nothing in the file proves it. Totals may be too high by up to "
        "that much."
    )


def possible_duplicate_contracts(db, level):
    count, value = repeated(db, "contracts", level)
    if not count:
        return ""
    return (
        f"Counted, but possibly listed twice: {counted(count, 'contract')}, worth {money(value)}, with the organization, vendor, day of signing "
        f"and value at award ({dollars(DUPLICATE_MIN_VALUE)} or more) of another under a different number. Some are separate orders "
        "signed on one day."
    )


def names_missing(db, source, table, column, amount, words):
    """How many of a source's records give no name, and why. ``words`` is (what the records are, what the name is of)."""
    db.setup("named")
    found = {
        row["kind"]: row
        for row in db.rows(
            "names_missing",
            {"source": source},
            table=table,
            column=column,
            amount=amount,
            scope="source = $source",
        )
    }
    if not found:
        return ""
    record, noun = words
    parts = [
        f"{counted(found[key]['records'], record)}, worth {money(found[key]['value'])}, {kind.in_words.format(noun=noun)}"
        for key, kind in NAME_KINDS.items()
        if key in found
    ]
    text = f"Some records name no {noun}: {'; '.join(parts)}. They are in the totals, but in no ranking or share of {noun}s."
    if "category" in found and noun == "recipient":
        text += " Leaving out the names of private individuals is normal practice, not a gap."
    return text


def programs_read(db, scope="true", params=None):
    """For how many federal grants the program was read from the description, and for how many it is not known."""
    db.setup("named")
    found = {row["is_read"]: row for row in db.rows("facts_programs", params or {}, scope=scope)}
    read, unknown = (found.get(key) for key in (True, False))
    if not read:
        return ""
    text = (
        f"For {counted(read['grants'], 'agreement')}, worth {money(read['value'])}, the department left the program blank and it was read "
        "from the description"
    )
    if unknown:
        text += (
            f"; for {unknown['grants']:,} more, worth {money(unknown['value'])}, the description names none"
        )
    return f"{text}."


def method_unknown(db):
    rows = db.rows("facts_contracts", {"from": CONTRACTS_FROM})
    if not rows:
        return ""
    low, high = (percent(pick(row["unknown_share"] for row in rows)) for pick in (min, max))
    share = low if low == high else f"{low} to {high}"
    years = year_ranges([row["year_start"] for row in rows])
    return f"How a contract was awarded is not stated for {share} of the contracts signed in {years}."


def undated(db):
    """How many council votes are published without a date, and how their dates were found."""
    empty = "(SELECT NULL AS vote_id, NULL AS agenda_item WHERE false)"
    details, meetings = "raw.toronto_vote_details", "raw.toronto_item_meetings"
    db.setup("dated_votes")
    row = db.rows(
        "facts_council_votes",
        vote_details=details if details in db.tables else empty,
        meetings=meetings
        if meetings in db.tables
        else "(SELECT NULL AS term, NULL AS body, NULL AS agenda_item, NULL AS basis, NULL::DATE AS first_day, "
        "NULL::DATE AS last_day WHERE false)",
    )[0]
    if not row["undated"]:
        return ""
    text = f"{percent(row['undated'] / row['votes'])} of votes are published without a date, most of them older ones."
    if row["by_meeting"]:
        text += (
            f" For {row['by_meeting']:,} of them the item's number names the meeting that voted, so its first day is given; a meeting can "
            "last several days."
        )
    if row["likely"]:
        text += f" For {row['likely']:,} more the next council meeting is given as the likely date"
        text += (
            f", which is right for {percent(row['guess_right'])} of the votes that do have one."
            if row["guess_right"]
            else "."
        )
    return text


def city_wide(db):
    if not db.has("raw.toronto_capital_by_ward"):
        return ""
    amounts = {row["ward_number"] or "": row["amount"] or 0 for row in db.rows("ward_capital")}
    total = sum(amounts.values())
    apart = sum(amount for ward, amount in amounts.items() if not ward.isdigit())
    return f"{percent(apart / total)} of the newest plan is labelled “City Wide”." if total and apart else ""


def central_method_unknown(db):
    years = db.once(central_contracts)
    worst = {}
    for measure in ("contracts", "value"):
        unknown = {
            start: row.get("unknown", {}).get(measure, 0) / sum(found[measure] for found in row.values())
            for start, row in years.items()
        }
        start = max(unknown, key=lambda day: unknown[day], default=None)
        if start and unknown[start]:
            words = "number" if measure == "contracts" else "value"
            worst[measure] = f"{unknown[start]:.1%} by {words} ({year_label(start)})"
    if not worst:
        return ""
    return (
        "Shares are of contracts that state how they were awarded; at most, those that do not were "
        f"{' and '.join(worst.values())}."
    )


def central_undated(db):
    if not db.has("raw.canadabuys_contract_history"):
        return ""
    db.setup("central_contracts")
    count = db.rows("facts_central_undated", {"above": DISCLOSED_ABOVE})[0]["contracts"]
    return f"So are {count:,} that give no award date." if count else ""


# The strictest and the loosest rules that still mean something, for facts_central_overlap.
OVERLAP_RULES = (
    {"short_numbers": False, "days": 30, "tolerance": 0.05},
    {"short_numbers": True, "days": 90, "tolerance": 0.25},
)


def central_overlap(db):
    if not db.has("raw.canadabuys_contract_history") or not db.has("raw.federal_contracts"):
        return ""
    db.setup("central_contracts", "vendor_key")
    shares = []
    for rules in OVERLAP_RULES:
        row = db.rows("facts_central_overlap", {"above": DISCLOSED_ABOVE, **rules})[0]
        if not row["found"]:
            return ""
        shares.append(percent(row["found"] / row["contracts"]))
    strict, loose = shares
    found = f"about {strict}" if strict == loose else f"between {strict} and {loose}"
    return (
        "Many of these contracts are also in the departments' own disclosure: approximate matching by "
        f"number, date, value and vendor finds {found} of them there, depending on how strict the "
        "match is. The rest may be missing from it or written differently."
    )


def lobbying_ontario_read(db):
    """How many registrations were read in full: the first reading of the register takes days."""
    if not db.has("core.lobbying_registrations"):
        return ""
    row = db.rows("facts_lobbying_ontario")[0]
    if not row["registrations"] or row["in_full"] == row["registrations"]:
        return ""
    return (
        f"Subjects and targets are known for {row['in_full']:,} of {row['registrations']:,} registrations; "
        "the others were not read in full yet."
    )


VENDORS = {"table": "named_contracts", "column": "vendor", "amount": "value", "words": ("contract", "vendor")}
RECIPIENTS = {
    "table": "named_grants",
    "column": "recipient",
    "amount": "value",
    "words": ("grant", "recipient"),
}
PAYEES = {"table": "named_payments", "column": "payee", "amount": "amount", "words": ("line", "payee")}


def purchases_gap(db):
    """How much of MPs' published totals their lines add up to, and in which quarters they fall short."""
    from export.pages.member_records import coverage, is_short  # which uses this module's caller

    found = {kind: days for (role, kind), days in db.once(coverage).items() if role == "mp"}
    total = sum(published for days in found.values() for _, published in days.values())
    if not total:
        return ""
    share = sum(lines for days in found.values() for lines, _ in days.values()) / total
    if share >= 0.9995:
        return "They add up to those totals."
    short = sorted({day for kind, days in found.items() for day in days if is_short(db, "mp", kind, day)})
    where = (
        f" Nearly all that is missing is in {', '.join(period_words(day, 'quarter') for day in short)}."
        if short
        else ""
    )
    return f"They add up to {share:.1%} of those totals.{where}"


def senate_gap(db):
    """How much of senators' published travel their itemized trips add up to."""
    from export.pages.member_records import coverage

    days = db.once(coverage).get(("senator", "travel"), {})
    total = sum(published for _, published in days.values())
    if not total:
        return ""
    share = sum(lines for lines, _ in days.values()) / total
    return f"The trips listed add up to {percent(share)} of the travel in senators' quarterly totals; the rest is not itemized."


def boards_in_year(db, start):
    """How far Ontario's school boards were over their plans in one school year, and how much more they took in."""
    rows = [
        row
        for row in db.rows("finances_school_boards")
        if row["year_start"] == start and row["budget"] and row["spent"] is not None
    ]
    if not rows:
        return ""
    over = sum(row["spent"] / row["budget"] - 1 >= SIGNAL_RULES["board_over"] for row in rows)
    more, extra = (
        sum((row[done] or 0) - (row[planned] or 0) for row in rows)
        for done, planned in (("spent", "budget"), ("revenue", "planned_revenue"))
    )
    earlier = sum(row["earlier_grants"] or 0 for row in rows)
    of_it = f", of which {money(earlier)} was grants for earlier years" if earlier > 0 else ""
    boards = f"All {len(rows)} boards" if over == len(rows) else f"{over} of the {len(rows)} boards"
    return (
        f"{boards} were {percent(SIGNAL_RULES['board_over'])} or more over plan that year. Together they spent {money(more)} more than planned "
        f"and took in {money(extra)} more{of_it}."
    )


FACTS: dict[str, Callable[..., str]] = {
    fact.__name__: fact
    for fact in (
        purchases_gap,
        senate_gap,
        lobbying_ontario_read,
        possible_duplicate_grants,
        programs_read,
        method_unknown,
        undated,
        city_wide,
        central_method_unknown,
        central_undated,
        central_overlap,
    )
}
FACTS["boards_2023"] = partial(boards_in_year, start=date(2023, 9, 1))
FACTS |= {
    f"possible_duplicate_contracts_{level}": partial(possible_duplicate_contracts, level=level)
    for level in ("federal", "toronto")
}
FACTS |= {
    # "no_name_federal_contracts" and so on, from the source's key.
    f"no_name_{source.replace('.', '_')}": partial(names_missing, source=source, **kind)
    for kind, sources in (
        (VENDORS, ("federal.contracts", "toronto.awarded_contracts", "toronto.non_competitive_contracts")),
        (RECIPIENTS, ("federal.grants", "toronto.community_grants")),
        (
            PAYEES,
            (
                "public_accounts.transfer_payments",
                "public_accounts.professional_services",
                "federal_finances.land_and_buildings",
                "ontario.payments",
                "toronto.consulting",
            ),
        ),
    )
    for source in sources
}
