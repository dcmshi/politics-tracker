"""Every way a government's spending is counted, side by side.

Different pages need different sources: one is monthly, another names programs, another sorts all
governments by the same purposes. So two totals for one government and year can both be right.
This is the one place that adds up each way (BASES in export/sources.py, ``ways`` in
export/config.py) and that says, beside a figure, how it compares with the others. Pages take their
totals from here too, so a figure and its explanation cannot disagree.
"""

import re
from collections import defaultdict

from export.common import basis_block, cad, cited, share, year_end, year_label
from export.config import (
    ACCOUNT_LINES,
    BALANCE_GAPS,
    DISCLOSED_ABOVE,
    FINAL_ACCOUNTS,
    GOVERNMENTS,
    LEVELS,
    PERIOD_NOTES,
    REVENUE_KINDS,
)
from export.headlines import lower_first
from export.sources import BASES, SOURCES

DEBT = "Debt charges"
BASIS_OF = {basis.label: key for key, basis in BASES.items()}


def counts(db):
    """{(basis, level): {first day of a complete year: {sector: dollars}}}. Use db.once(counts)."""
    found = defaultdict(lambda: defaultdict(dict))
    for key, basis in BASES.items():
        if basis.source:
            params = {"source": basis.source, "measure": basis.measure, "leaves_out": list(basis.leaves_out)}
            for row in db.rows("basis_amounts", params):
                found[key, row["level"]][row["year_start"]][row["sector"]] = row["amount"] or 0
    # One way is a published statement, not rows of core.spending.
    for row in db.rows("basis_accounts") if db.has("core.finances") else []:
        found[row["basis"], row["level"]][row["year_start"]][row["sector"]] = row["amount"] or 0
    return {key: dict(years) for key, years in found.items()}


def totals(db, basis, level):
    """{first day of a complete year: dollars} by one way of counting."""
    years = db.once(counts).get((basis, level), {})
    return {start: sum(sectors.values()) for start, sectors in years.items()}


def headline_totals(db, level):
    """The same for the way a government's headline total is counted."""
    return totals(db, GOVERNMENTS[level].ways[0], level)


def way_ref(db, basis, as_of=None, extra=""):
    """The source of a way of counting, for a footer."""
    return db.ref(BASES[basis].source, as_of, extra=extra, basis=basis)


def sector_years(db):
    """{level: {sector: {year start: dollars}}} by purpose, the way sectors are compared."""
    result = {}
    for level, government in GOVERNMENTS.items():
        sectors = defaultdict(dict)
        for start, amounts in db.once(counts).get((government.sectors_by, level), {}).items():
            for sector, amount in amounts.items():
                sectors[sector or "Other"][start] = amount
        if sectors:
            result[level] = dict(sectors)
    return result


def explorer_basis(level):
    from export.pages.explore import EXPLORERS  # which uses this module

    return SOURCES[EXPLORERS[level].organizations]["basis"]


def by_sector(db, basis, level):
    """{year start: {sector: dollars}}. The explorer sorts organizations by their programs, so its own
    sorting is used for the way it counts."""
    from export.pages.explore import trees

    if basis == explorer_basis(level):
        tree = db.once(trees).get(level)
        return tree.sector_amounts if tree else {}
    return db.once(counts).get((basis, level), {})


# --- Sources that fill no standard table: their rows, or none when they are not loaded ---


def all_governments(db):
    """Every government as one, newest year, by sector."""
    return db.rows("all_governments") if db.has("raw.cofog") else []


def small_contracts(db):
    """Federal purchases of $10,000 and under by department, newest full year."""
    return db.rows("small_contracts") if db.has("raw.federal_small_contracts") else []


def central_contracts(db):
    """{year start: {method: its contracts and value}} of the central buying department. Use db.once(...)."""
    if not db.has("raw.canadabuys_contract_history"):
        return {}
    db.setup("central_contracts")
    years = defaultdict(dict)
    for row in db.rows("central_contracts", {"above": DISCLOSED_ABOVE, "last_day": db.last_day}):
        years[row["year_start"]][row["method"]] = row
    return dict(years)


def provincial_health(db):
    """What Ontario pays for health by year, forecasts marked."""
    return db.rows("provincial_health") if db.has("raw.cihi_ontario_health_spending") else []


# --- Why two figures differ -------------------------------------------------------


def counted_row(basis, start, amount, total=None, here=False):
    return {
        "basis": basis_block(BASES[basis]),
        "period_label": year_label(start),
        "amount": cad(amount),
        "share": share(amount, total) if total else None,
        "here": here,
    }


def difference(db, level, about, here, start=None, sector=None, shown=None):
    """One figure under each way of counting it, or None when there is only one.

    ``here`` is the way used by the block ``about``. ``start`` picks a year; a way without that year
    is left out, or gives its newest when none is picked. ``shown`` is (amount, total) when the block
    prints its own figure for the sector. Totals also say what takes the headline's count to the
    final accounts, when both are among them.
    """
    government = GOVERNMENTS[level]
    ways = government.ways
    if sector:
        # Ways that sort the money, and the headline's for the one thing it does set apart.
        ways = tuple(dict.fromkeys([ways[0], government.sectors_by, explorer_basis(level)]))
    rows, printed = [], {}
    for basis in dict.fromkeys([here, *ways]):
        years = by_sector(db, basis, level) if sector else totals(db, basis, level)
        year = start or max(years, default=None)
        if sector and shown and basis == here:
            rows.append(counted_row(basis, year, *shown, here=True))
        elif year in years and sector:
            amount = years[year].get(sector)
            if amount:
                rows.append(counted_row(basis, year, amount, sum(years[year].values()), basis == here))
        elif year in years:
            rows.append(counted_row(basis, year, years[year], None, basis == here))
            printed[basis] = year
    if len(rows) < 2 or not rows[0]["here"]:
        return None
    topic = {None: "in total", DEBT: "on interest"}.get(sector) or f"on {lower_first(sector)}"
    return {
        "about": about,
        "level": level,
        "subject": f"{government.name} spending {topic}",
        "rows": rows,
        **spending_steps(db, level, printed),
    }


# --- Why two results, or two spending totals, of one year differ -------------------

PROGRAMS, INTEREST = "Program spending", "Interest on debt"


def revenue_kind(item):
    """The kind a line of revenue belongs to. A total that is not split has none."""
    if item is None or item == "Revenues":
        return "Revenue"
    return next(name for name, pattern in REVENUE_KINDS if re.search(pattern, item, re.IGNORECASE))


def result_parts(db, basis, level):
    """{year start: {part: dollars}}: what a government took in, and below zero what it spent, by one way of counting.

    The parts of a year add up to its result. A year without revenue or spending is left out.
    """
    if basis == FINAL_ACCOUNTS:
        rows = db.rows(
            "balance_revenue_final",
            {
                "source": "government_finances.reference_tables",
                "report": "ontario_finances.annual_report",
                "level": level,
                "total": ACCOUNT_LINES[level]["revenue"],
            },
        )
    else:
        rows = db.rows("balance_revenue", {"source": BASES[basis].source, "level": level})
    years = defaultdict(lambda: defaultdict(float))
    for row in rows:
        years[row["year_start"]][revenue_kind(row["item"])] += row["amount"]
    spent = db.once(counts).get((basis, level), {})
    for start in set(years) & set(spent):
        for sector, amount in spent[start].items():
            years[start][INTEREST if sector == DEBT else PROGRAMS] -= amount
    return {start: dict(parts) for start, parts in sorted(years.items()) if start in spent}


def result_changes(db, level):
    """{year start: (result by the other count, result in the final accounts, {part: change})}, or {} when a count is missing."""
    gap = BALANCE_GAPS.get(level)
    if not gap or not db.has("core.finances"):
        return {}
    other, final = (result_parts(db, basis, level) for basis in (gap.other, FINAL_ACCOUNTS))
    found = {}
    for start in sorted(set(other) & set(final)):
        before, after = other[start], final[start]
        if "Revenue" in before or "Revenue" in after:  # one of them does not split its revenue
            before, after = (
                {
                    "Revenue": sum(
                        amount for part, amount in parts.items() if part not in (PROGRAMS, INTEREST)
                    ),
                    PROGRAMS: parts.get(PROGRAMS, 0),
                    INTEREST: parts.get(INTEREST, 0),
                }
                for parts in (before, after)
            )
        changes = {
            part: after.get(part, 0) - before.get(part, 0) for part in dict.fromkeys([*after, *before])
        }
        found[start] = (sum(before.values()), sum(after.values()), changes)
    return found


def all_result_changes(db):
    """{level: result_changes}. Use db.once(...)."""
    return {level: result_changes(db, level) for level in BALANCE_GAPS}


def corrected_later(level, start):
    """Whether the final accounts of a year were corrected afterwards, so that part of a change is that correction."""
    notes = PERIOD_NOTES.get(BASES[FINAL_ACCOUNTS].source, ())
    return any(note.level in (None, level) and note.first <= start <= note.last for note in notes)


def step_label(part, amount):
    """A step from one result to another in words that say which way it went. Spending is taken off a result, so a step
    below zero is more spending: 'Program spending' beside a minus would read as less."""
    return f"{'More' if amount < 0 else 'Less'} {lower_first(part)}" if part in (PROGRAMS, INTEREST) else part


def steps(before, after, parts, note=None):
    """From one figure to another by {part: dollars}. ``note`` says how to read the signs, where the labels do not."""
    return {
        "from": cad(before),
        "to": cad(after),
        "parts": [
            {"label": part, "amount": cad(amount)}
            for part, amount in sorted(parts.items(), key=lambda item: (-abs(item[1]), item[0]))
            if abs(amount) >= 1e6
        ],
        "note": note,
    }


def spending_steps(db, level, printed):
    """What takes a government's spending from the count beside its final accounts (BALANCE_GAPS) to those, and why.

    ``printed`` is {basis: year} of the totals a reader sees. Empty unless both are there for one year, or when the
    final accounts of that year were corrected later: the reason would not be the whole one.
    """
    gap = BALANCE_GAPS.get(level)
    start = printed.get(FINAL_ACCOUNTS)
    if not gap or not start or printed.get(gap.other) != start or corrected_later(level, start):
        return {}
    changes = db.once(all_result_changes)[level].get(start)
    if not changes:
        return {}
    # A result falls by what is spent, so the signs turn.
    parts = {step_label(part, changes[2][part]): -changes[2][part] for part in (PROGRAMS, INTEREST)}
    before, after = (totals(db, basis, level)[start] for basis in (gap.other, FINAL_ACCOUNTS))
    return {"steps": steps(before, after, parts), "why": gap.why_spending, **cited(gap.source)}


def result_difference(db, level, about, here):
    """A government's result of the newest year by both counts, and what takes one to the other.

    ``here`` is the way used by the block ``about``. None when only one count is loaded.
    """
    changes = db.once(all_result_changes).get(level)
    if not changes:
        return None
    start = max(changes)
    before, after, parts = changes[start]
    gap = BALANCE_GAPS[level]
    rows = [counted_row(gap.other, start, before), counted_row(FINAL_ACCOUNTS, start, after)]
    rows = [{**row, "here": row["basis"]["label"] == BASES[here].label} for row in rows]
    return {
        "about": about,
        "level": level,
        "subject": f"{GOVERNMENTS[level].name} revenue less spending",
        "rows": sorted(rows, key=lambda row: not row["here"]),
        "steps": steps(
            before,
            after,
            {step_label(part, amount): amount for part, amount in parts.items()},
            "Below zero makes the result worse.",
        ),
        "why": gap.why,
        **cited(gap.source),
    }


def telling_sectors(db, level):
    """The largest sector, and the two whose newest shares depend most on how they are counted."""
    own, other = (
        by_sector(db, basis, level) for basis in (GOVERNMENTS[level].sectors_by, explorer_basis(level))
    )
    if not own:
        return []
    amounts = own[max(own)]
    largest = max(amounts, key=lambda name: (amounts[name], name or ""))
    others = other[max(other)] if other else {}

    def gap(name):
        return abs(amounts[name] / sum(amounts.values()) - others[name] / sum(others.values()))

    both = sorted(name for name in amounts if name and others.get(name))
    return list(dict.fromkeys([largest, *sorted(both, key=gap, reverse=True)[:2]]))


def chart_in(section):
    """The chart a page's field holds: itself, the first of a group, or the first of a list."""
    if isinstance(section, dict) and "sources" not in section:
        section = next(iter(section.values()), None)
    if isinstance(section, list):
        section = section[0] if section else None
    return section if isinstance(section, dict) and "sources" in section else None


def explain(db, page, blocks, by_purpose=(), headline=()):
    """A page's ``differences``: for each block that counts a government another way than its headline.

    ``blocks`` is {field of the page: governments it is about}. Those in ``by_purpose`` also compare
    the sectors where the reader is most likely to meet another figure. Those in ``headline`` show the
    headline's own count, and are set beside the others too.
    """
    found = []
    for about, levels in blocks.items():
        chart = chart_in(page.get(about))
        for level in levels if chart else ():
            ways = GOVERNMENTS[level].ways
            used = [BASIS_OF[ref["basis"]["label"]] for ref in chart["sources"] if ref["basis"]]
            here = next((basis for basis in used if basis in ways), None)
            if not here:
                continue
            if here != ways[0] or about in headline:
                found.append(difference(db, level, about, here))
            if about in by_purpose:
                found += [
                    difference(db, level, about, here, sector=sector) for sector in telling_sectors(db, level)
                ]
    return [row for row in found if row]


# --- Every way, for the About page --------------------------------------------------


def all_ways(db):
    """Each government's ways of counting with their newest amounts, and every other measure of money."""
    groups = []
    for level in LEVELS:
        rows = [
            counted_row(basis, max(years), years[max(years)])
            for basis in GOVERNMENTS[level].ways
            if (years := totals(db, basis, level))
        ]
        groups.append({"level": level, "ways": rows, "other_measures": []})
    if (
        db.has("core.contracts")
        or db.has("core.grants")
        or db.has("core.payments")
        or db.has("core.spending")
    ):
        db.setup("suspect_awards", "vendor_key", "contracts")
        amounts = defaultdict(lambda: defaultdict(float))
        for row in db.rows("measure_years"):
            known = row["year_start"] if row["is_plan"] else year_end(row["year_start"])
            if known <= db.last_day and row["source"] in SOURCES:
                amounts[row["level"], SOURCES[row["source"]]["basis"]][row["year_start"]] += (
                    row["amount"] or 0
                )
        for level, basis, rows in (
            ("federal", "small_contracts", small_contracts(db)),
            (
                "federal",
                "central_contracts",
                [
                    {"year_start": start, "amount": found["value"]}
                    for start, methods in db.once(central_contracts).items()
                    for found in methods.values()
                ],
            ),
            (
                "ontario",
                "provincial_health",
                [row for row in provincial_health(db) if not row["is_forecast"]],
            ),
        ):
            for row in rows:
                amounts[level, basis][row["year_start"]] += row["amount"] or 0
        for group in groups:
            group["other_measures"] = [
                counted_row(basis, max(years), years[max(years)])
                for (level, basis), years in sorted(amounts.items())
                if level == group["level"]
            ]
    together = all_governments(db)
    if together:
        start, total = together[0]["year_start"], sum(row["amount"] for row in together)
        groups.append(
            {"level": None, "ways": [counted_row("all_governments", start, total)], "other_measures": []}
        )
    return [group for group in groups if group["ways"] or group["other_measures"]] or None
