"""Sections about whole governments' finances: debt and interest, revenue, taxes not collected, tax measures,
government businesses, school boards, the City's taxes and reserves, and who came to council.

They read core.finances, core.counts and core.attendance. Each chart draws one statement of one source,
because no two count alike; lines marked is_total are never added to their parts, and what is held on
a day (a debt, a reserve) is never mixed with what is earned or spent in a year.

Two registries at the end say which page shows each: a government's own page (export/pages/levels.py) or its
finances page (export/pages/finances.py).
"""

from collections import defaultdict
from statistics import median, quantiles

from export import headlines as say
from export.common import (
    bar,
    breaks,
    breaks_of,
    cad,
    compared_stat,
    iso,
    note,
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
from export.config import ACCOUNT_LINES as LINES
from export.config import LARGEST_BARS, LARGEST_LINES, MIN_PLAN, MIN_SESSIONS, PERIOD_NOTES
from export.counts import INTEREST, PROGRAMS, result_changes
from export.pages import spending as sp

ACCOUNTS = "government_finances.reference_tables"
TOGETHER = "government_finances.consolidated"
TAXES_OWED = "federal_finances.taxes_receivable"
GIVEN_UP = "federal_finances.debts_written_off"
LOSSES = "federal_finances.losses"
MEASURES = "federal_finances.tax_expenditures"
CROWN = "federal_finances.crown_corporations"
BOARDS = "ontario_finances.school_board_finances"
REQUESTS = "ontario_finances.standard_accounts"
PLANNED = "Planned at start"  # as the pages name a plan approved before the year began
NAME = {"federal": "Federal", "ontario": "Ontario's"}


# --- Reading the tables -------------------------------------------------------------------


def lines(db, source, statement=None):
    """One published statement, or [] when it is not loaded."""
    if not db.has("core.finances"):
        return []
    return db.rows("finances_lines", {"source": source, "statement": statement})


def by_year(rows, *items, sign=1):
    """{first day of the year: dollars} of the lines with these names, added up."""
    found = defaultdict(float)
    for row in rows:
        if row["item"] in items and row["amount"] is not None:
            found[row["period_start"]] += sign * row["amount"]
    return dict(found)


def grouped(rows, key):
    """{key(row): {first day of the year: dollars}}; a row whose key is None is left out."""
    found = defaultdict(lambda: defaultdict(float))
    for row in rows:
        name = key(row)
        if name is not None and row["amount"] is not None:
            found[name][row["period_start"]] += row["amount"]
    return {name: dict(years) for name, years in found.items()}


def cuts(source, level, **items):
    """config.BREAKS of a source as events, each on the lines it touches.

    ``items`` is {key of a line: the published items it is worked out from}.
    """
    events = []
    for found in breaks_of(source, level=level):
        event = {"date": iso(found.day), "label": found.label, "text": found.text, "kind": "break"}
        touched = [key for key, names in items.items() if not found.items or set(found.items) & set(names)]
        if len(touched) == len(items):
            events.append(event)
        else:
            events += [{**event, "series_key": key} for key in touched]
    return events


def ratio(part, total):
    """{year: part / total} for the years that have both."""
    return {day: part[day] / total[day] for day in part if total.get(day)}


def key_of(label):
    return slug(label).replace("-", "_")


def body(name):
    """An organization under one name: the revenue agency is listed with and without a suffix."""
    return name.removesuffix(" (Adm. Activities)")


def short(label):
    """'Transportation services : Transit' -> 'Transit'."""
    return label.split(" : ")[-1].removesuffix(" - Other")


# --- The whole government's accounts ----------------------------------------------------------

ALL_STATEMENTS = {
    "federal": ("Revenues", "Expenses", "Total liabilities, net debt and the accumulated deficit"),
    "ontario": ("Ontario",),
}


def accounts(db, level):
    """({debt, interest, revenue, spending: {year: dollars}}, the rows) of one government."""
    rows = [row for name in ALL_STATEMENTS[level] for row in lines(db, ACCOUNTS, name)]
    return {key: by_year(rows, item) for key, item in LINES[level].items()}, rows


def whole_accounts(db, level):
    """Everything a government took in and spent, as far back as its accounts are published."""
    found, _ = accounts(db, level)
    if not found["revenue"]:
        return None
    named = LINES[level]
    block = time_series(
        [("spending", "Spending", level, found["spending"]), ("revenue", "Revenue", level, found["revenue"])],
        "year",
        "cad",
        [db.ref(ACCOUNTS, year_end(max(found["revenue"])), extra=sp.real_caveat(db, level))],
        db,
        cuts(ACCOUNTS, level, spending=[named["spending"]], revenue=[named["revenue"]]),
    )
    subject = {"federal": "The federal government", "ontario": "Ontario"}[level]
    return titled(block, say.surplus_or_gap(block, subject))


def balance_changes(db):
    """How the federal result of each year changed between the monthly accounts to March and the final ones, and by what."""
    found = result_changes(db, "federal")
    if not found:
        return None
    restated = [note for note in PERIOD_NOTES.get(ACCOUNTS, ()) if note.level in (None, "federal")]
    newest = max(found)
    block = {
        "headline": None,
        "rows": [
            {
                "fiscal_year": year_label(start),
                "monthly": cad(before),
                "final": cad(after),
                "change": cad(after - before),
                "revenue": cad(parts["Revenue"]),
                # What was spent on top: above zero makes the result worse.
                "program_spending": cad(-parts[PROGRAMS]),
                "interest": cad(-parts[INTEREST]),
                "restated": any(note.first <= start <= note.last for note in restated),
            }
            for start, (before, after, parts) in found.items()
        ],
        "sources": [db.ref(ACCOUNTS, year_end(newest)), db.ref(sp.MONTHLY, year_end(newest))],
    }
    return titled(block, say.balance_changes(block))


def debt(db, level):
    """What a government owes and what it pays in interest."""
    found, rows = accounts(db, level)
    if not found["debt"] or not found["interest"]:
        return None
    named = LINES[level]
    newest = year_end(max(found["debt"]))
    owed = [("net_debt", "Net debt", level, found["debt"])]
    deficits = by_year(rows, "Accumulated deficit")
    if deficits:
        owed.append(("accumulated_deficit", "Accumulated deficit", level, deficits))
    words = (
        "Net debt is all that is owed less cash and other financial assets, on March 31."
        + (" The accumulated deficit also takes off buildings, equipment and land." if deficits else "")
        + f" {sp.real_caveat(db, level)}"
    )
    block = time_series(
        owed,
        "year",
        "cad",
        [db.ref(ACCOUNTS, newest, extra=words)],
        db,
        cuts(ACCOUNTS, level, net_debt=[named["debt"]], **({"accumulated_deficit": []} if deficits else {})),
    )
    interest = time_series(
        [("interest", "Interest", level, found["interest"])],
        "year",
        "cad",
        [db.ref(ACCOUNTS, newest, extra=sp.real_caveat(db, level))],
        db,
        cuts(ACCOUNTS, level, interest=[named["interest"]]),
    )
    return {
        "owed": titled(block, say.per_person_trend(block, "net_debt", f"{NAME[level]} net debt")),
        "owed_to_gdp": debt_to_gdp(db) if level == "federal" else None,
        "owed_to_revenue": debt_to_revenue(db, level, found) if level != "federal" else None,
        "interest": titled(
            interest, say.per_person_trend(interest, "interest", f"{NAME[level]} interest on debt")
        ),
        "interest_to_revenue": interest_to_revenue(db, level, found),
        "interest_by_kind": interest_by_kind(db) if level == "federal" else None,
        "rates": rates(db) if level == "federal" else None,
    }


def debt_to_gdp(db):
    if not db.has("raw.fiscal_reference_tables"):
        return None
    shares = {row["year_start"]: row["share"] for row in db.rows("finances_debt_to_gdp")}
    if not shares:
        return None
    block = time_series(
        [("debt_to_gdp", "Accumulated deficit, share of GDP", "federal", shares)],
        "year",
        "percent",
        [db.ref(ACCOUNTS, year_end(max(shares)))],
        events=cuts(ACCOUNTS, "federal", debt_to_gdp=[]),
    )
    return titled(
        block,
        say.share_and_peak(
            block, "debt_to_gdp", "The federal accumulated deficit equalled {} of the economy"
        ),
    )


def debt_to_revenue(db, level, found):
    named = LINES[level]
    shares = ratio(found["debt"], found["revenue"])
    block = time_series(
        [("debt_to_revenue", "Net debt, share of a year's revenue", level, shares)],
        "year",
        "percent",
        [db.ref(ACCOUNTS, year_end(max(shares)))],
        events=cuts(ACCOUNTS, level, debt_to_revenue=[named["debt"], named["revenue"]]),
    )
    return titled(
        block,
        say.share_and_peak(
            block, "debt_to_revenue", f"{NAME[level]} net debt equalled {{}} of a year's revenue"
        ),
    )


def interest_to_revenue(db, level, found):
    named = LINES[level]
    shares = ratio(found["interest"], found["revenue"])
    newest = max(shares)
    block = time_series(
        [("interest_to_revenue", "Interest, share of revenue", level, shares)],
        "year",
        "percent",
        [db.ref(ACCOUNTS, year_end(newest))],
        events=cuts(ACCOUNTS, level, interest_to_revenue=[named["interest"], named["revenue"]]),
    )
    block["wholes"] = [whole(found["revenue"][newest], f"revenue in {year_label(newest)}", level)]
    of = {"federal": "federal", "ontario": "Ontario's"}[level]
    return titled(
        block,
        say.share_and_peak(block, "interest_to_revenue", f"Interest took {{}} of {of} revenue"),
    )


# Kind of debt -> how a line of the interest table belongs to it. In 2022-23 the table stopped naming what the
# smaller market debts cost, so they are together in every year.
def kind_of_debt(row):
    if row["item"] == "Unmatured debt":
        return (
            "Bonds"
            if row["detail"] == "Interest on marketable bonds"
            else "Treasury bills and other market debt"
        )
    if row["item"].startswith("Pension"):
        return "Pensions and other future benefits"
    return "Other accounts"


def interest_by_kind(db):
    source = "federal_finances.debt_charges"
    parts = grouped(lines(db, source), kind_of_debt)
    if not parts:
        return None
    newest = max(max(years) for years in parts.values())
    order = sorted(parts, key=lambda name: -parts[name].get(newest, 0))
    extra = "Interest on pensions is a cost worked out for what is owed to retired and current staff, not a payment to lenders."
    block = stacked(
        [(key_of(name), name, parts[name]) for name in order],
        "year",
        [db.ref(source, year_end(newest), extra=extra)],
        events=breaks(source),
    )
    return titled(block, say.shares(block, "federal interest"))


RATES = {
    "policy_rate": "Bank of Canada policy rate",
    "treasury_bill_3_month": "Three-month Treasury bills",
    "bond_yield_over_10_years": "Federal bonds of over 10 years",
}


def rates(db):
    """What borrowing costs now. Beside the interest, never in one plot with it."""
    found = defaultdict(dict)
    for row in db.rows("finances_interest_rates"):
        found[row["series"]][row["year_start"]] = row["rate"] / 100
    if not found:
        return None
    newest = max(max(years) for years in found.values())
    block = time_series(
        [(key, label, "federal", found[key]) for key, label in RATES.items() if key in found],
        "year",
        "percent",
        [
            db.ref(
                "apis.interest_rates",
                year_end(newest),
                extra="Averages of the twelve months of each fiscal year.",
            )
        ],
    )
    return titled(
        block, say.rate(block, "policy_rate", "The Bank of Canada's policy rate averaged {value} in {period}")
    )


# --- Where the money comes from ---------------------------------------------------------------

# Lines whose published name says little on its own.
PLAIN = {
    "Other taxes and duties": "GST, customs and other duties",
    "Other direct program expenses": "Running the government",
    "Other transfer payments": "Other grants and transfers",
    "Major transfers to persons": "Benefits to people",
    "Major transfers to provinces, territories and municipalities": "Provinces and municipalities",
    "Net actuarial losses": "Pensions revalued",
    "Public debt charges": "Interest on debt",
    "Pollution pricing proceeds returned to Canadians": "Carbon pricing money returned",
    # Small, below zero in some years, and a line of its own only since 2019-20.
    "Pollution pricing proceeds to be returned to Canadians": "Other revenues",
}


def share_lines(parts, level, whole_years):
    """Each part's share of the whole in each year, largest first, for LinePanels: at most eight."""
    newest = max(whole_years)
    order = sorted(parts, key=lambda name: (-parts[name].get(newest, 0), name))
    return [(key_of(name), name, level, ratio(parts[name], whole_years)) for name in order]


def federal_revenue(db):
    """Each kind of revenue as a share of all of it, since 1966-67."""
    rows = lines(db, ACCOUNTS, "Revenues")
    parts = grouped(rows, lambda row: None if row["is_total"] else PLAIN.get(row["item"], row["item"]))
    if not parts:
        return None
    total = by_year(rows, "Total revenues")
    found = share_lines(parts, "federal", total)
    block = time_series(
        found,
        "year",
        "percent",
        [db.ref(ACCOUNTS, year_end(max(total)))],
        events=cuts(ACCOUNTS, "federal", **{key: [] for key, *_ in found}),
    )
    block["wholes"] = [whole(total[max(total)], year_label(max(total)), "federal")]
    return titled(block, say.main_shares(block, "federal revenue"))


OWN_TAXES = {
    "Personal Income Tax": "Personal income tax",
    "Sales Tax": "Sales tax",
    "Corporations Tax": "Corporate income tax",
}


def ontario_kind(row):
    """The kind of revenue a line of the annual report belongs to: the largest taxes by name."""
    if row["item"] == "Taxation":
        return OWN_TAXES.get(row["detail"], "Other taxes")
    if row["item"].startswith("Transfers from Government of Canada"):
        return "Federal transfers"
    if row["item"].startswith("Fees, Donations"):
        return "Hospitals’, schools’ and colleges’ own income"
    if row["item"].startswith("Income from Investment in Government"):
        return "Government businesses"
    return "Fees and other revenue"


def ontario_revenue(db):
    """Each kind of revenue as a share of all of it, with hospitals, schools and colleges in."""
    source = "ontario_finances.annual_report"
    rows = lines(db, source, "Revenue by source")
    parts = grouped(rows, ontario_kind)
    if not parts:
        return None
    total = defaultdict(float)
    for years in parts.values():
        for day, amount in years.items():
            total[day] += amount
    found = share_lines(parts, "ontario", total)
    held = defaultdict(list)
    for row in rows:
        held[key_of(ontario_kind(row))].append(row["item"])
    block = time_series(
        found,
        "year",
        "percent",
        [db.ref(source, year_end(max(total)))],
        events=cuts(source, "ontario", **{key: held[key] for key, *_ in found}),
    )
    block["wholes"] = [whole(total[max(total)], year_label(max(total)), "ontario")]
    return titled(block, say.main_shares(block, "Ontario's revenue"))


def business_name(detail):
    """One line for the electricity companies, listed with a holding company in the first year."""
    if detail.startswith("Ontario Power Generation"):
        return "Ontario Power Generation and Hydro One"
    return detail


def businesses(db):
    """What Ontario expects from each business it owns. Every figure is the newest forecast made for its year."""
    source = "ontario_finances.quarterly_revenue"
    rows = [
        row
        for row in lines(db, source)
        if row["item"] == "Income from government businesses" and row["measure"] == "planned"
    ]
    parts = grouped(rows, lambda row: business_name(row["detail"]))
    if not parts:
        return None
    newest = max(max(years) for years in parts.values())
    order = sorted(parts, key=lambda name: (-parts[name].get(newest, 0), name))
    running = newest if year_end(newest) > db.last_day else None
    block = time_series(
        [(key_of(name), name, "ontario", parts[name]) for name in order],
        "year",
        "cad",
        [
            db.ref(
                source,
                extra="Each year shows the last forecast made during it, usually in the third quarter; the audited result can differ. "
                "Electricity is one line because the province publishes one.",
            )
        ],
        partial_after=running,
        partial_label="Forecast",
    )
    return titled(
        block,
        say.top_line(
            block,
            "Of the businesses Ontario owns, {name} was expected to bring in the most in {period}: {value}",
        ),
    )


def federal_flow(db):
    """Federal revenue and spending in the newest year, from one statement of the audited accounts."""
    earned = lines(db, ACCOUNTS, "Revenues")
    spent = lines(db, ACCOUNTS, "Expenses")
    if not earned or not spent:
        return None
    start = min(max(row["period_start"] for row in rows) for rows in (earned, spent))
    into = leaves(db, earned, start, "Other revenues")
    out = leaves(db, spent, start, "Direct program expenses", split=("Direct program expenses",))
    nodes = [
        *(
            {"id": key_of(name), "label": PLAIN.get(name, name), "level": None, "sector": None}
            for name, _ in into
        ),
        {"id": "federal", "label": "Federal government", "level": "federal", "sector": None},
        *(
            {
                "id": key_of(name),
                "label": PLAIN.get(name, name),
                "level": None,
                "sector": "debt_charges" if name == "Public debt charges" else None,
            }
            for name, _ in out
        ),
    ]
    links = [{"source": key_of(name), "target": "federal", "value": cad(amount)} for name, amount in into]
    links += [{"source": "federal", "target": key_of(name), "value": cad(amount)} for name, amount in out]
    gap = sum(amount for _, amount in out) - sum(amount for _, amount in into)
    if round(gap):
        side = {
            "id": "gap",
            "label": "Borrowing and other sources" if gap > 0 else "Surplus",
            "level": None,
            "sector": None,
        }
        nodes.append(side)
        ends = ("gap", "federal") if gap > 0 else ("federal", "gap")
        links.append({"source": ends[0], "target": ends[1], "value": cad(abs(gap))})
    block = {
        "headline": None,
        "fiscal_year": year_label(start),
        "nodes": nodes,
        "links": links,
        "sources": [db.ref(ACCOUNTS, year_end(start))],
        "wholes": [whole(sum(amount for _, amount in out), year_label(start), "federal")],
    }
    return titled(block, say.flow_shares(block, "federal", "Ottawa"))


def leaves(db, rows, start, rest, split=()):
    """[(line, dollars)] of one year that add up to its total, largest first.

    A line in ``split`` gives way to the lines of the statement of that name when they are its exact parts.
    An amount below zero cannot be drawn, so it is taken off ``rest``, or the largest line without it.
    """
    found = {
        row["item"]: row["amount"] for row in rows if row["period_start"] == start and not row["is_total"]
    }
    for name in split:
        parts = {
            row["item"]: row["amount"]
            for row in lines(db, ACCOUNTS, name)
            if row["period_start"] == start and not row["is_total"]
        }
        if (
            parts
            and all(amount > 0 for amount in parts.values())
            and abs(sum(parts.values()) - found[name]) < 1
        ):
            del found[name]
            found |= parts
            rest = max(parts, key=lambda item: parts[item])
    below = sum(amount for amount in found.values() if amount < 0)
    if below:
        found[rest if rest in found else max(found, key=lambda item: found[item])] += below
    return sorted(
        ((name, amount) for name, amount in found.items() if amount > 0), key=lambda row: (-row[1], row[0])
    )


# --- Money not collected -----------------------------------------------------------------------

AGES = {
    "Less than one year": "Under 1 year",
    "1 to 2 years": "1 to 5 years",
    "2 to 3 years": "1 to 5 years",
    "3 to 4 years": "1 to 5 years",
    "4 to 5 years": "1 to 5 years",
    "Over 5 years": "Over 5 years",
}
WAYS_GIVEN_UP = {
    "Write-off": "Written off",
    "Forgiveness": "Forgiven",
    "Remission": "Remitted by the government",
    "Waiver": "Waived",
}


def uncollected(db):
    """Taxes owed, debts given up and money lost. Three counts of three things, never added together."""
    owed, given_up, lost = lines(db, TAXES_OWED), lines(db, GIVEN_UP), new_losses(db)
    if not owed or not given_up or not lost:
        return None
    return {
        "taxes_owed": taxes_owed(db, owed),
        "written_off": written_off(db, given_up),
        "written_off_by": largest_bodies(
            db,
            GIVEN_UP,
            given_up,
            "{name} wrote off, forgave or waived the most in {period}: {value}",
        ),
        "losses": losses(db, lost),
        "losses_by": largest_bodies(
            db, LOSSES, lost, "{name} reported the most new losses in {period}: {value}"
        ),
        "stats": uncollected_stats(db, owed, given_up, lost),
        "written_off_rows": len(written_off_rows(given_up)),
        "losses_rows": len(loss_rows(lines(db, LOSSES))),
    }


def new_losses(db):
    """The total of each kind of loss; what became of it is in lines of its own."""
    return [row for row in lines(db, LOSSES) if row["is_total"]]


def uncollected_stats(db, owed, given_up, lost):
    ages = [row for row in owed if row["item"] in AGES]
    total = grouped(ages, lambda _: "all")["all"]
    old = by_year(owed, "Over 5 years")
    on_day = "On March 31, {}".format
    return [
        *compared_stat(
            "taxes_owed",
            "Taxes assessed and not yet paid",
            "cad",
            total,
            lambda end: db.ref(TAXES_OWED, end),
            lambda day: on_day(day.year + 1),
        ),
        *compared_stat(
            "taxes_owed_old",
            "Of which owed for over five years",
            "percent",
            ratio(old, total),
            lambda end: db.ref(TAXES_OWED, end),
            lambda day: on_day(day.year + 1),
            convert=share,
            wholes=lambda day: [whole(total[day], on_day(day.year + 1), "federal")],
        ),
        *compared_stat(
            "written_off",
            "Debts written off, forgiven or waived",
            "cad",
            grouped(given_up, lambda _: "all")["all"],
            lambda end: db.ref(GIVEN_UP, end),
        ),
        *compared_stat(
            "losses",
            "New losses of money and property",
            "cad",
            grouped(lost, lambda _: "all")["all"],
            lambda end: db.ref(LOSSES, end),
        ),
    ]


def taxes_owed(db, rows):
    parts = grouped(rows, lambda row: AGES.get(row["item"]))
    newest = max(max(years) for years in parts.values())
    allowance = -by_year(rows, "Allowance").get(newest, 0)
    words = (
        f"The government does not expect to collect {say.money(allowance)} of it; that is not taken off here."
        if allowance
        else ""
    )
    block = stacked(
        [(key_of(name), name, parts[name]) for name in dict.fromkeys(AGES.values()) if name in parts],
        "year",
        [db.ref(TAXES_OWED, year_end(newest), caveat=words)],
    )
    return titled(
        block,
        say.total_with_part(
            block,
            key_of("Over 5 years"),
            f"{{total}} in assessed federal taxes was unpaid on March 31, {newest.year + 1}; {{part}} of it had been owed for over five years",
        ),
    )


def written_off(db, rows):
    parts = grouped(rows, lambda row: WAYS_GIVEN_UP.get(row["item"], row["item"]))
    newest = max(max(years) for years in parts.values())
    order = [name for name in WAYS_GIVEN_UP.values() if name in parts]
    block = stacked(
        [(key_of(name), name, parts[name]) for name in order], "year", [db.ref(GIVEN_UP, year_end(newest))]
    )
    return titled(
        block,
        say.total_change(
            block, "Federal organizations wrote off, forgave or waived {value} owed to them in {period}"
        ),
    )


def kind_of_loss(row):
    if row["statement"].startswith("Losses of revenues"):
        return "Tax and other revenue, through fraud"
    if row["statement"].startswith("Losses of public money"):
        return "Public money"
    return (
        "Property, by accident or damage"
        if row["detail"].startswith("Accidental")
        else "Property, by theft or other offences"
    )


LOSS_ORDER = (
    "Public money",
    "Tax and other revenue, through fraud",
    "Property, by accident or damage",
    "Property, by theft or other offences",
)


def losses(db, rows):
    parts = grouped(rows, kind_of_loss)
    # Each kind starts in another year. A year that lacks one would look like a year without such losses.
    first = max(min(years) for years in parts.values())
    newest = max(max(years) for years in parts.values())
    estimate = sum(
        row["amount"]
        for row in rows
        if row["period_start"] == newest and (row["detail"] or "").startswith("Cases before the Courts")
    )
    words = (
        f"Of the lost revenue of {year_label(newest)}, {say.money(estimate)} is the revenue agency's estimate for cases still before the courts."
        if estimate
        else ""
    )
    block = stacked(
        [
            (key_of(name), name, {day: amount for day, amount in parts[name].items() if day >= first})
            for name in LOSS_ORDER
            if name in parts
        ],
        "year",
        [db.ref(LOSSES, year_end(newest), extra=words)],
    )
    return titled(
        block, say.total_change(block, "Federal organizations reported {value} in new losses in {period}")
    )


def largest_bodies(db, source, rows, text):
    """The organizations with the most of something in its newest year."""
    newest = max(row["period_start"] for row in rows)
    amounts = defaultdict(float)
    for row in rows:
        if row["period_start"] == newest:
            amounts[body(row["organization"])] += row["amount"]
    order = sorted(amounts.items(), key=lambda item: (-item[1], item[0]))
    block = ranked(
        [bar(name, cad(amount)) for name, amount in order[:LARGEST_BARS] if cad(amount) > 0],
        "cad",
        year_label(newest),
        [db.ref(source, year_end(newest))],
    )
    if not block:
        return None
    block["wholes"] = [whole(sum(amounts.values()), year_label(newest), "federal")]
    return titled(block, say.top_bar(block, text))


def written_off_rows(rows):
    found = defaultdict(float)
    for row in rows:
        law = row["detail"] if not (row["detail"] or "").startswith("Other (Provide") else None
        found[
            row["fiscal_year"], body(row["organization"]), WAYS_GIVEN_UP.get(row["item"], row["item"]), law
        ] += row["amount"]
    return [
        {"fiscal_year": year, "organization": name, "action": action, "law": law, "amount": cad(amount)}
        for (year, name, action, law), amount in sorted(
            found.items(),
            key=lambda item: (-int(item[0][0][:4]), -item[1], item[0][1], item[0][2], item[0][3] or ""),
        )
    ]


OUTCOMES = {
    "Loss": "amount",
    "Recovered in the year": "recovered",
    "Expected to be recovered": "expected",
    "Not expected to be recovered": "not_expected",
}


def loss_rows(rows):
    """One row per organization, kind of loss and year. A part the table leaves blank is not known to be nothing."""
    found = defaultdict(lambda: dict.fromkeys(OUTCOMES.values()))
    for row in rows:
        place = found[row["fiscal_year"], body(row["organization"]), kind_of_loss(row)]
        column = OUTCOMES[row["item"]]
        place[column] = (place[column] or 0) + row["amount"]
    return [
        {
            "fiscal_year": year,
            "organization": name,
            "kind": kind,
            **{column: cad(amount) for column, amount in amounts.items()},
        }
        for (year, name, kind), amounts in sorted(
            found.items(),
            key=lambda item: (-int(item[0][0][:4]), -(item[1]["amount"] or 0), item[0][1], item[0][2]),
        )
    ]


# --- What tax measures cost --------------------------------------------------------------------

GROUPS = {
    "Tax expenditure": "Tax measure",
    "Refundable tax credit classified as transfer payment": "Refundable credit, also counted as spending",
    "Tax measure other than tax expenditure": "Part of the basic tax system",
}
BASIC = "Tax measure other than tax expenditure"


def tax_measures(db):
    """The costliest tax measures. They have no total: each is estimated as if it alone were ended."""
    rows = db.rows("finances_tax_measures") if db.has("core.finances") else []
    # What the ministry lists beside its tax expenditures, such as the basic personal amount, is how the
    # tax works for everyone. It stays in the table.
    known = [row for row in rows if (row["estimate"] or 0) > 0 and row["measure_group"] != BASIC]
    if not known:
        return None
    year, later = (
        known[0]["estimate_year"],
        next((row["projection_year"] for row in known if row["projection_year"]), None),
    )
    largest = ranked(
        [
            bar(
                row["tax_measure"],
                cad(row["estimate"]),
                remark="; ".join(
                    filter(
                        None,
                        [
                            f"projected for {later.year}: {say.money(row['projection'])}"
                            if later and row["projection"]
                            else None,
                            "also counted as spending"
                            if row["measure_group"].startswith("Refundable")
                            else None,
                        ],
                    )
                )
                or None,
            )
            for row in known[:LARGEST_BARS]
        ],
        "cad",
        f"Tax year {year.year}",
        [
            db.ref(
                MEASURES,
                year_end(year),
                extra=f"{year.year} is the newest year that is not a projection. Parts of the basic tax system, such as the basic personal "
                "amount, are in the full list only.",
            )
        ],
    )
    text = f"The costliest of {len(known)} federal tax measures with an estimated cost is {{name}}: {{value}} in {year.year}"
    return {
        "largest": titled(largest, say.top_bar(largest, text)),
        "over_time": measures_over_time(db, [row["tax_measure"] for row in known[:LARGEST_LINES]]),
        "rows": len(rows),
    }


def measures_over_time(db, names):
    rows = [row for row in lines(db, MEASURES) if row["is_total"] and row["item"] in names]
    years = grouped(rows, lambda row: row["item"])
    planned = min((row["period_start"] for row in rows if row["measure"] == "planned"), default=None)
    block = time_series(
        [(key_of(name), name, "federal", years[name]) for name in names],
        "year",
        "cad",
        [db.ref(MEASURES, extra="Dollars of each year. Each year is from the newest report that covers it.")],
        partial_after=planned,
        partial_label="Projection",
    )
    return titled(block, say.largest_rise(block))


def measure_rows(db):
    return [
        {
            "measure": row["tax_measure"],
            "group": GROUPS.get(row["measure_group"], row["measure_group"]),
            "estimate_year": row["estimate_year"].year if row["estimate_year"] else None,
            "estimate": cad(row["estimate"]),
            "projection_year": row["projection_year"].year if row["projection_year"] else None,
            "projection": cad(row["projection"]),
        }
        for row in db.rows("finances_tax_measures")
    ]


# --- Crown corporations and plans ----------------------------------------------------------------


def crown_corporations(db):
    rows = db.rows("finances_crown_corporations") if db.has("core.finances") else []
    if not rows:
        return None
    newest = max(row["year_start"] for row in rows)
    now = sorted(
        (row for row in rows if row["year_start"] == newest and row["expenses"]),
        key=lambda row: (-row["expenses"], row["organization"]),
    )
    period = year_label(newest)
    source = db.ref(CROWN, year_end(newest))

    def remark(row):
        parts = [
            f"net {'income' if row['net_income'] >= 0 else 'loss'} {say.money(abs(row['net_income']))}"
            if row["net_income"] is not None
            else None,
            f"{say.money(row['from_government'])} from government bodies" if row["from_government"] else None,
        ]
        return "; ".join(filter(None, parts)) or None

    largest = ranked(
        [bar(row["organization"], cad(row["expenses"]), remark=remark(row)) for row in now[:LARGEST_BARS]],
        "cad",
        period,
        [source],
    )
    names = [row["organization"] for row in now[:LARGEST_LINES]]
    results = time_series(
        [
            (
                key_of(name),
                name,
                "federal",
                {
                    row["year_start"]: row["net_income"]
                    for row in rows
                    if row["organization"] == name and row["net_income"] is not None
                },
            )
            for name in names
        ],
        "year",
        "cad",
        [source],
    )
    return {
        "largest": titled(
            largest,
            say.top_bar(
                largest, "{name} had the highest costs of the federal Crown corporations in {period}: {value}"
            ),
        ),
        "results": titled(
            results,
            say.losses_of(
                [(row["organization"], row["net_income"]) for row in now],
                "federal Crown corporations",
                period,
            ),
        ),
        "rows": len(rows),
    }


def crown_rows(db):
    amounts = ("from_others", "from_government", "expenses", "net_income", "dividends")
    rows = db.rows("finances_crown_corporations")
    return [
        {
            "fiscal_year": row["fiscal_year"],
            "organization": row["organization"],
            "is_self_supporting": row["is_self_supporting"],
            **{key: cad(row[key]) for key in amounts},
        }
        for row in sorted(
            rows, key=lambda row: (-row["year_start"].year, -(row["expenses"] or 0), row["organization"])
        )
    ]


def plan_by_type(db):
    """The Main Estimates by type of spending beside what was spent."""
    rows = db.rows("finances_plan_by_type") if db.has("core.finances") else []
    done = [row for row in rows if row["spent"] is not None and row["planned"]]
    if not done:
        return None
    start = max(row["year_start"] for row in done)
    block = {
        "headline": None,
        "fiscal_year": year_label(start),
        "scope": None,
        "budget_label": PLANNED,
        "rows": [
            {"label": row["category"], "budget": cad(row["planned"]), "actual": cad(row["spent"])}
            for row in done
            if row["year_start"] == start
        ],
        "sources": [
            db.ref("federal_finances.main_estimates", year_end(start)),
            db.ref(
                "federal.infobase_object", year_end(start), extra="Before money departments earn themselves."
            ),
        ],
    }
    return titled(block, say.over_plan(block, "types of federal spending"))


# --- Ontario: school boards, money asked for during the year, social assistance ---------------------


def school_boards(db):
    rows = db.rows("finances_school_boards") if db.has("core.finances") else []
    rows = [row for row in rows if row["budget"] and row["spent"] is not None]
    if not rows:
        return None
    newest = max(row["year_start"] for row in rows)
    now = sorted(
        (row for row in rows if row["year_start"] == newest), key=lambda row: (-row["budget"], row["board"])
    )
    ref = db.ref(
        BOARDS, year_end(newest), extra="The number of pupils is not loaded, so nothing here is per pupil."
    )
    totals = {
        column: grouped(
            [{"period_start": row["year_start"], "amount": row[column]} for row in rows], lambda _: "all"
        )["all"]
        for column in ("budget", "spent")
    }
    total = time_series(
        [("spent", "Spent", "ontario", totals["spent"]), ("budget", PLANNED, "ontario", totals["budget"])],
        "year",
        "cad",
        [ref],
    )
    # Boards' plans and results for a year are in one return, so both gaps are of the same boards.
    gaps = {
        key: grouped(
            [
                {
                    "period_start": row["year_start"],
                    "amount": row[done] - row[planned] if None not in (row[done], row[planned]) else None,
                }
                for row in rows
            ],
            lambda _: "all",
        ).get("all", {})
        for key, done, planned in (("spending", "spent", "budget"), ("revenue", "revenue", "planned_revenue"))
    }
    funded = time_series(
        [
            ("spending", "Spent above plan", "ontario", gaps["spending"]),
            ("revenue", "Taken in above plan", "ontario", gaps["revenue"]),
        ],
        "year",
        "cad",
        [db.ref(BOARDS, year_end(newest))],
    )
    largest = {
        "headline": None,
        "fiscal_year": year_label(newest),
        "scope": None,
        "budget_label": PLANNED,
        "rows": [
            {"label": row["board"], "budget": cad(row["budget"]), "actual": cad(row["spent"])}
            for row in now[: say.FULL_CHART]
        ],
        "sources": [ref],
    }
    return {
        "total": titled(total, say.spent_and_planned(total, f"Ontario's {len(now)} school boards")),
        "funded": titled(funded, say.funded(funded)),
        "largest": titled(largest, say.over_plan(largest, "largest school boards")),
        "rows": len(rows),
    }


def board_rows(db):
    return [
        {
            "fiscal_year": row["fiscal_year"],
            "board": row["board"],
            "budget": cad(row["budget"]),
            "spent": cad(row["spent"]),
            "difference": cad(row["spent"] - row["budget"])
            if None not in (row["spent"], row["budget"])
            else None,
            "gap_share": share(row["spent"] - row["budget"], row["budget"])
            if row["spent"] is not None and row["budget"] and row["budget"] >= MIN_PLAN
            else None,
            "revenue_difference": cad(row["revenue"] - row["planned_revenue"])
            if None not in (row["revenue"], row["planned_revenue"])
            else None,
            "administration": cad(row["administration"]),
            "surplus": cad(row["surplus"]),
        }
        for row in sorted(
            db.rows("finances_school_boards"), key=lambda row: (-row["year_start"].year, row["board"])
        )
    ]


def mid_year_requests(db):
    """What ministries asked the legislature for after the year had begun."""
    rows = [row for row in lines(db, REQUESTS, "Supplementary Estimates") if row["amount"]]
    if not rows:
        return None
    years = grouped(rows, lambda _: "all")["all"]
    by_body = defaultdict(lambda: defaultdict(float))
    for row in rows:
        by_body[row["period_start"]][row["organization"]] += row["amount"]
    ref = db.ref(
        REQUESTS,
        caveat="Only the years for which we hold such a request. A year that is not here may have had none, or its pages may be missing.",
    )

    def remark(day):
        name, amount = max(by_body[day].items(), key=lambda item: (item[1], item[0]))
        return f"most for {name}: {say.money(amount)}"

    block = ranked(
        [bar(year_label(day), cad(years[day]), remark=remark(day)) for day in sorted(years)],
        "cad",
        f"{year_label(min(years))} to {year_label(max(years))}",
        [ref],
    )
    return {
        "by_year": titled(
            block,
            say.highest_bar(
                block, "Ontario ministries asked for the most extra money during {name}: {value}"
            ),
        ),
        "rows": table(
            [
                {
                    "fiscal_year": row["fiscal_year"],
                    "organization": row["organization"],
                    "kind": row["item"],
                    "program": row["detail"],
                    "amount": cad(row["amount"]),
                }
                for row in sorted(
                    rows,
                    key=lambda row: (
                        -row["period_start"].year,
                        -row["amount"],
                        row["organization"],
                        row["detail"] or "",
                    ),
                )
            ],
            [ref],
        ),
    }


def social_assistance(db):
    """How many cases a month, averaged over each full fiscal year. A measure of service, not of dollars."""
    source = "ontario_finances.social_assistance"
    months = defaultdict(list)
    for row in counts(db, source):
        if row["unit"] == "cases":
            months[sp.fiscal_year_start(row["period_start"])].append(row["value"])
    years = {start: round(sum(found) / 12) for start, found in months.items() if len(found) == 12}
    if not years:
        return None
    block = time_series(
        [("cases", "Cases in an average month", "ontario", years)],
        "year",
        "count",
        [
            db.ref(
                source,
                year_end(max(years)),
                extra="Until 1997 the figures cover the programs that came before the two of today.",
            )
        ],
    )
    return titled(
        block,
        say.count_trend(
            block,
            "cases",
            "{value} families and single people were on social assistance in an average month of {period}",
        ),
    )


def counts(db, source):
    """A series of counts without the periods whose number is not published."""
    if not db.has("core.counts"):
        return []
    return [row for row in db.rows("finances_counts", {"source": source}) if row["value"] is not None]


# --- The City -------------------------------------------------------------------------------------


def city_finances(db):
    """Property tax, reserves, debt, companies and staff, from the return the City files each year."""
    taxes = lines(db, "city_finances.property_tax")
    if not taxes:
        return None
    return {
        "tax_levy": tax_levy(db, taxes),
        "tax_by_class": tax_by_class(db, taxes),
        "debt": city_debt(db),
        "debt_by_purpose": city_debt_by_purpose(db),
        "reserves": city_reserves(db),
        "companies": city_companies(db),
        "staff": city_staff(db),
        "police": police_staff(db),
    }


def tax_levy(db, rows):
    levies = {
        part: by_year([row for row in rows if row["is_total"] and row["detail"] == part], "Total")
        for part in ("City", "School boards")
    }
    block = time_series(
        [
            ("city_levy", "For the City", "toronto", levies["City"]),
            ("school_levy", "For school boards", "toronto", levies["School boards"]),
        ],
        "year",
        "cad",
        [
            db.ref(
                "city_finances.property_tax",
                year_end(max(levies["City"])),
                extra=sp.real_caveat(db, "toronto"),
            )
        ],
        db,
    )
    return titled(block, say.per_person_trend(block, "city_levy", "The City’s property tax"))


def tax_by_class(db, rows):
    newest = max(row["period_start"] for row in rows)
    amounts = sorted(
        (
            (row["amount"], row["item"])
            for row in rows
            if row["period_start"] == newest and row["detail"] == "City" and not row["is_total"]
        ),
        reverse=True,
    )
    total = sum(amount for amount, _ in amounts)
    small = sum(amount for amount, _ in amounts if amount < sp.MIN_SECTOR)
    block = ranked(
        [bar(name, cad(amount)) for amount, name in amounts if amount >= sp.MIN_SECTOR],
        "cad",
        year_label(newest),
        [
            db.ref(
                "city_finances.property_tax",
                year_end(newest),
                extra="Only the City's part. Rented apartment buildings are “Multi-residential”; most condominiums are “Residential”."
                + (f" Classes below $1 million, {say.money(small)} in all, have no bar." if small else ""),
            )
        ],
    )
    block["wholes"] = [whole(total, year_label(newest), "toronto")]
    return titled(
        block,
        say.top_part(block, total, "{name} property made up {share} of the City’s property tax in {period}"),
    )


def city_debt(db):
    source = "city_finances.debt"
    years = by_year(lines(db, source, "Net long-term debt"), "Total")
    if not years:
        return None
    block = time_series(
        [("net_debt", "Net long-term debt", "toronto", years)],
        "year",
        "cad",
        [db.ref(source, year_end(max(years)), extra=f"As of December 31. {sp.real_caveat(db, 'toronto')}")],
        db,
    )
    return titled(block, say.per_person_trend(block, "net_debt", "The City’s net long-term debt"))


def city_debt_by_purpose(db):
    source = "city_finances.debt"
    rows = [row for row in lines(db, source, "Net long-term debt") if not row["is_total"]]
    if not rows:
        return None
    newest = max(row["period_start"] for row in rows)
    amounts = sorted(
        (
            (row["amount"], short(row["item"]))
            for row in rows
            if row["period_start"] == newest and cad(row["amount"]) > 0
        ),
        reverse=True,
    )
    block = ranked(
        [bar(name, cad(amount)) for amount, name in amounts],
        "cad",
        f"December 31, {newest.year}",
        [db.ref(source, year_end(newest))],
    )
    block["wholes"] = [whole(sum(amount for amount, _ in amounts), f"December 31, {newest.year}", "toronto")]
    total = sum(amount for amount, _ in amounts)
    return titled(
        block, say.top_part(block, total, "{name} made up {share} of what the City owed on {period}")
    )


HOLDINGS = ("Reserve funds", "Reserves", "Set aside by law or agreement")


def city_reserves(db):
    source = "city_finances.reserves"
    rows = lines(db, source)
    parts = grouped([row for row in rows if row["is_total"]], lambda row: row["detail"])
    if set(parts) != set(HOLDINGS):
        return None
    newest = max(max(years) for years in parts.values())
    uncollected_charges = sum(
        row["amount"]
        for row in rows
        if row["period_start"] == newest and "Uncollected" in row["item"] and not row["is_total"]
    )
    words = (
        f"What is set aside by law includes {say.money(uncollected_charges)} in development charges billed and not yet received."
        if uncollected_charges
        else ""
    )
    block = stacked(
        [(key_of(name), name, parts[name]) for name in reversed(HOLDINGS)],
        "year",
        [db.ref(source, year_end(newest), extra=words)],
    )
    return titled(
        block,
        say.total_with_part(
            block,
            key_of("Set aside by law or agreement"),
            "The City held {total} in reserves at the end of {period}, {part} of it for a purpose set by law or agreement",
        ),
    )


RESULTS = {
    "City's share of net income": "the City’s share of net income",
    "Dividends paid to the City": "dividends paid to the City",
}


def city_companies(db):
    """Profit and dividends of the companies in the City's newest return."""
    source = "city_finances.companies"
    rows = [row for row in lines(db, source) if row["item"] in RESULTS]
    if not rows:
        return None
    newest = max(row["period_start"] for row in rows)
    current = {row["organization"] for row in rows if row["period_start"] == newest}
    parts = grouped(
        rows,
        lambda row: (
            f"{row['organization'].removesuffix(' Corporation')}: {RESULTS[row['item']]}"
            if row["organization"] in current
            else None
        ),
    )
    order = sorted(parts, key=lambda name: (-parts[name].get(newest, 0), name))
    block = time_series(
        [(key_of(name), name, "toronto", parts[name]) for name in order],
        "year",
        "cad",
        [db.ref(source, year_end(newest))],
    )
    paid = sum(
        row["amount"] for row in rows if row["period_start"] == newest and row["item"].startswith("Dividends")
    )
    return titled(
        block,
        say.amount_in(
            paid, year_label(newest), "The companies the City owns paid it {value} in dividends in {period}"
        ),
    )


def city_staff(db):
    """Funded positions of the City and its agencies by service, the eight largest."""
    source = "city_finances.staff"
    rows = [row for row in counts(db, source) if row["organization"] == "City and its agencies"]
    services = defaultdict(lambda: defaultdict(float))
    total = defaultdict(float)
    for row in rows:
        if not row["is_total"]:
            services[row["item"]][row["period_start"]] += row["value"]
            total[row["period_start"]] += row["value"]
    if not services:
        return None
    newest = max(total)
    order = sorted(services, key=lambda name: (-services[name].get(newest, 0), name))[:8]
    block = time_series(
        [
            (key_of(name), name, "toronto", {day: round(value) for day, value in services[name].items()})
            for name in order
        ],
        "year",
        "count",
        [
            db.ref(
                source,
                year_end(newest),
                extra="Full-time, part-time and seasonal positions, each counted as one. Joint local boards are left out.",
            )
        ],
    )
    every = {
        **block,
        "nominal": [
            {"key": "all", "label": "All", "points": [[iso(day), round(total[day])] for day in sorted(total)]}
        ],
    }
    return titled(
        block,
        say.count_trend(every, "all", "The City and its agencies had {value} funded positions in {period}"),
    )


POLICE = {"Uniform": "Uniformed officers", "Civilian": "Civilian staff", "Parking": "Parking enforcement"}


def police_staff(db):
    source = "city_finances.police_by_rank"
    kinds = defaultdict(lambda: defaultdict(float))
    for row in counts(db, source):
        if row["item"] in POLICE:
            kinds[row["item"]][row["period_start"]] += row["value"]
    if "Uniform" not in kinds:
        return None
    newest = max(kinds["Uniform"])
    block = time_series(
        [
            (key_of(name), name, "toronto", dict(kinds[kind]))
            for kind, name in POLICE.items()
            if kind in kinds
        ],
        "year",
        "count",
        [
            db.ref(
                source,
                year_end(newest),
                extra="Part-time and temporary staff, school crossing guards and volunteers are left out.",
            )
        ],
    )
    return titled(
        block,
        say.count_trend(
            block, key_of(POLICE["Uniform"]), "Toronto police had {value} uniformed officers in {period}"
        ),
    )


# --- Every government together -------------------------------------------------------------------


def together(db):
    """(revenue and costs, net debt) of every government in Canada as one, by Statistics Canada."""
    rows = [row for row in lines(db, TOGETHER) if row["organization"].startswith("Consolidated Canadian")]
    earned, spent = (
        by_year([row for row in rows if row["kind"] == "flow"], item) for item in ("Revenue", "Expense")
    )
    owed = by_year([row for row in rows if row["kind"] == "balance"], "Net financial worth", sign=-1)
    if not earned or not owed:
        return None, None
    ref = db.ref(TOGETHER, year_end(max(earned)), extra=sp.real_caveat(db, "federal"))
    accounts = time_series(
        [("spending", "Costs", "federal", spent), ("revenue", "Revenue", "federal", earned)],
        "year",
        "cad",
        [ref],
        db,
    )
    words = "What governments owe less the financial assets they hold, on the last day of the year."
    net_debt = time_series(
        [("net_debt", "Net debt of all governments", "federal", owed)],
        "year",
        "cad",
        [db.ref(TOGETHER, year_end(max(owed)), extra=f"{words} {sp.real_caveat(db, 'federal')}")],
        db,
    )
    return (
        titled(accounts, say.surplus_or_gap(accounts, "All governments in Canada together")),
        titled(
            net_debt, say.per_person_trend(net_debt, "net_debt", "The net debt of all governments in Canada")
        ),
    )


# --- Who came to council ---------------------------------------------------------------------------


def attendance_rows(db):
    """One row per member and term, in order of name: attendance is never a ranking."""
    source_rows = db.rows("finances_attendance") if db.has("core.attendance") else []
    found = defaultdict(dict)
    for row in source_rows:
        found[row["term"], row["person_name"]]["council" if row["is_council"] else "other"] = row
    rows = []
    for (term, name), parts in found.items():
        row = {"term": term, "name": name}
        for key in ("council", "other"):
            part = parts.get(key)
            row |= {
                f"{key}_sessions": part["sessions"] if part else 0,
                f"{key}_attended": part["attended"] if part else 0,
                f"{key}_share": share(part["attended"], part["sessions"])
                if part and part["sessions"] >= MIN_SESSIONS
                else None,
            }
        rows.append(row)
    return sorted(rows, key=lambda row: (-int(row["term"][:4]), row["name"]))


def attendance(db):
    """How often members came to council, by term: the middle member, and where most of them lie."""
    rows = db.once(attendance_rows)
    terms = defaultdict(list)
    for row in rows:
        if row["council_share"] is not None:
            terms[row["term"]].append(row["council_share"])
    if not terms:
        return None
    bars = []
    for term, shares in sorted(terms.items(), key=lambda item: -int(item[0][:4])):
        if len(shares) < 2:
            continue
        tenths = quantiles(shares, n=10, method="inclusive")
        bars.append(
            bar(
                term,
                round(median(shares), 4),
                remark=f"{len(shares)} members; the middle 80% between {say.pct(tenths[0])} and {say.pct(tenths[-1])}",
            )
        )
    block = ranked(
        bars,
        "percent",
        "Council terms, newest first",
        [
            db.ref(
                "city_finances.attendance",
                extra=f"A member needs {MIN_SESSIONS} sessions in a term to be counted, so a term that has just begun is not here.",
                money=False,
            )
        ],
    )
    return {"by_term": titled(block, say.attendance(bars)), "rows": len(rows)} if block else None


# --- Lists in files of their own -------------------------------------------------------------------


def files_of(**files):
    """{name: list} without the lists that have no rows."""
    return {name: rows for name, rows in files.items() if rows}


def federal_lists(db):
    if not db.has("core.finances"):
        return {}
    return files_of(
        written_off=table(written_off_rows(lines(db, GIVEN_UP)), [db.ref(GIVEN_UP)]),
        losses=table(loss_rows(lines(db, LOSSES)), [db.ref(LOSSES)]),
        tax_measures=table(measure_rows(db), [db.ref(MEASURES)]),
        crown_corporations=table(crown_rows(db), [db.ref(CROWN)]),
    )


def ontario_lists(db):
    if not db.has("core.finances"):
        return {}
    return files_of(school_boards=table(board_rows(db), [db.ref(BOARDS)]))


def attendance_list(db):
    return files_of(
        attendance=table(db.once(attendance_rows), [db.ref("city_finances.attendance", money=False)])
    )


# Cautions about these sections, printed beside each one's first chart.
NOTES = {
    "federal": [
        note(
            "Unpaid is not lost",
            "A large part of what is owed at the end of the year is not due yet, and some of it is under objection or appeal. Writing off a debt "
            "takes it out of the books. For most kinds of write-off the Canada Revenue Agency can still collect it later.",
            "uncollected",
            source=(
                "Canada Revenue Agency, financial statements for 2024–25, notes 2 and 9",
                "https://www.canada.ca/en/revenue-agency/corporate/about-canada-revenue-agency-cra/departmental-performance-reports/2024-25-departmental-results-report/2024-25-financial-statements/cra-fs-administered-activities.html",
            ),
        ),
        note(
            "These have no total",
            "Each estimate supposes that only that measure ends and that nobody acts differently because of it. Ending several at once would "
            "change the others, so the finance ministry warns against adding them up.",
            "tax_measures",
        ),
        note(
            "Above the plan is not over budget",
            "The plan here is the Main Estimates, tabled before the year began. Parliament approves more during the year, and that is not in it.",
            "plan_by_type",
        ),
    ],
    "ontario": [
        note(
            "Above the plan is not a reason",
            "A board's plan is made before the school year starts. The files do not say why one board spent more than it planned. Revenue above plan "
            "beside it shows how much was paid for with money that came later.",
            "school_boards",
        ),
        note(
            "A request is not overspending",
            "Supplementary Estimates ask the legislature to approve more money before it is spent, for an emergency, a new agreement or a program "
            "that began after the budget.",
            "mid_year_requests",
        ),
    ],
}

# {level: {page field: the source whose particular years (config.PERIOD_NOTES) are explained beside it}}.
NOTED_PERIODS = {
    "federal": {"balance_changes": ACCOUNTS},
    "ontario": {"school_boards.funded": BOARDS},
}

# {page field: {level: builder}}. What is spent, by whom and on whom: the page of the government.
SPENDING = {
    "school_boards": {"ontario": school_boards},
    "social_assistance": {"ontario": social_assistance},
}
# What comes in, what is owed and what is owned: the finances page of the government.
FINANCES = {
    "whole_accounts": {level: lambda db, level=level: whole_accounts(db, level) for level in LINES},
    "balance_changes": {"federal": balance_changes},
    "debt": {level: lambda db, level=level: debt(db, level) for level in LINES},
    "revenue_by_kind": {"federal": federal_revenue, "ontario": ontario_revenue},
    "money_flow": {"federal": federal_flow},
    "businesses": {"ontario": businesses},
    "uncollected": {"federal": uncollected},
    "tax_measures": {"federal": tax_measures},
    "crown_corporations": {"federal": crown_corporations},
    "plan_by_type": {"federal": plan_by_type},
    "mid_year_requests": {"ontario": mid_year_requests},
    "city_finances": {"toronto": city_finances},
}
# These draw shares, parts, or what is owed: a government's totals by other counts say nothing about them.
NOT_ALL_SPENDING = {
    "balance_changes",
    "debt",
    "revenue_by_kind",
    "plan_by_type",
}
