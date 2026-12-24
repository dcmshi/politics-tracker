"""What the cautions about a source say that only its data can tell: {placeholder: words}.

A caveat in export/sources.py names a placeholder; the function here works it out, so the
sentence changes with the data. One that has nothing to report gives "".
"""

from export.common import dollars, percent, year_ranges
from export.config import CONTRACTS_FROM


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


FACTS = {fact.__name__: fact for fact in (duplicates, method_unknown, undated, city_wide)}
