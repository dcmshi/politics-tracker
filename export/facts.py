"""What the cautions about a source say that only its data can tell: {placeholder: words}.

A caveat in export/sources.py names a placeholder; the function here works it out, so the
sentence changes with the data. One that has nothing to report gives "".
"""

from export.common import dollars, percent, year_label, year_ranges
from export.config import CONTRACTS_FROM, DISCLOSED_ABOVE
from export.counts import central_contracts


def duplicates(db):
    row = db.rows("facts_grants")[0]
    if not row["repeats"]:
        return ""
    return (
        f"{row['repeats']:,} agreements worth {dollars(row['value'])} repeat another in department, program, recipient, dates, "
        "amount and description, under a different id. They are counted, so totals may be too high by up to that much."
    )


def method_unknown(db):
    rows = db.rows("facts_contracts", {"from": CONTRACTS_FROM})
    if not rows:
        return ""
    low, high = (percent(pick(row["unknown_share"] for row in rows)) for pick in (min, max))
    share = low if low == high else f"{low} to {high}"
    years = year_ranges([row["year_start"] for row in rows])
    return f"How a contract was awarded is not stated for {share} of the contracts signed in {years}."


def undated(db):
    share = db.rows("facts_council_votes")[0]["undated"]
    return f"{percent(share)} of votes have no date, most of them older ones." if share else ""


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


FACTS = {
    fact.__name__: fact
    for fact in (
        lobbying_ontario_read,
        duplicates,
        method_unknown,
        undated,
        city_wide,
        central_method_unknown,
        central_undated,
        central_overlap,
    )
}
