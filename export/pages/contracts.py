"""contracts.json: contracts and grants.

Contract and grant values are commitments. They are never added to spending.
"""

from collections import defaultdict
from itertools import pairwise

from export import headlines as say
from export.common import (
    all_starts,
    answer,
    bar,
    cad,
    compared_stat,
    counted,
    iso,
    named,
    note,
    ranked,
    share,
    stacked,
    stat,
    table,
    time_series,
    titled,
    unnamed_bars,
    whole,
    windows,
    year_after,
    year_end,
    year_label,
    year_ranges,
    years_label,
)
from export.config import (
    BATCH_LINES,
    BATCH_RULES,
    CITY_CONTRACTS_FROM,
    CONTRACTS_FROM,
    GOVERNMENTS,
    INCOMPLETE_BEFORE,
    LEVEL_LABEL,
    LEVELS,
    METHOD_FROM,
    MIN_INCREASE,
    MIN_ORIGINAL,
    SIZE_BANDS,
)
from export.counts import central_contracts, small_contracts
from export.facts import possible_duplicates, programs_read
from export.pages.spending import real_caveat

FEDERAL = "federal.contracts"
CENTRAL = "canadabuys.contract_history"
CITY = "toronto.awarded_contracts"
CITY_SOLE = "toronto.non_competitive_contracts"
FEDERAL_GRANTS = "federal.grants"
# The federal grants of a period, as grants_top.sql takes them.
GRANTS_OF_PERIOD = (
    "level = 'federal' AND agreement_date >= $first AND agreement_date < $last + INTERVAL 1 YEAR"
)
# As written by queries/contracts_bids.sql.
NOT_STATED = "Number not stated"
# How a contract was awarded, as core.contracts.procurement_method and in the order of a stack.
# An advance notice names a supplier before the award and lets others object: the publisher counts
# it neither as a competition nor as none, so it is a method of its own in every figure.
METHODS = {
    "competitive": "Competitive contracts",
    "advance_notice": "Contracts after an advance notice",
    "non_competitive": "Contracts without competition",
    "unknown": "Not stated",
}


def refs(db, level, caveat=None):
    through = db.contract_years[level]["through"]
    if level == "federal":
        return [db.ref(FEDERAL, through, caveat)]
    return [db.ref(CITY, through, caveat), db.ref(CITY_SOLE, through)]


def contracts(db):
    result = {**contract_sections(db), **grant_sections(db)}
    contract_stats, grant_stats = result.pop("contract_stats"), result.pop("grant_stats")
    bands = result["size_bands"]
    return {
        **answer(bands),
        "stats": contract_stats + grant_stats,
        **result,
        **central_sections(db),
        "consulting": consulting(db),
        "small_contracts": small_contracts_table(db),
        "record_lists": {"possible_duplicates": len(db.once(possible_duplicates)) or None},
        "notes": notes(db),
    }


def contract_lists(db):
    """Lists the page fetches when a reader opens them."""
    rows = db.once(possible_duplicates)
    if not rows:
        return {}
    known = {"grants": FEDERAL_GRANTS, "contracts": FEDERAL}
    sources = [source for kind, source in known.items() if any(row["kind"] == kind for row in rows)]
    if any(row["level"] == "toronto" for row in rows):
        sources.append(CITY)
    return {
        "possible_duplicates": table(
            [
                {
                    "kind": row["kind"],
                    "level": row["level"],
                    "organization": row["organization"],
                    "name": row["name"],
                    "date": iso(row["day"]),
                    "agreed": cad(row["agreed"]),
                    "records": row["records"],
                    "repeated": cad(row["repeated"] or 0),
                    "references": "; ".join(row["references"]),
                }
                for row in rows
            ],
            [db.ref(source) for source in sources],
        )
    }


EMPTY_CONTRACTS = dict.fromkeys(
    [
        "size_bands",
        "contracts_by_year",
        "non_competitive_share",
        "non_competitive_share_by_count",
        "count_by_method",
        "value_by_method",
        "top_vendors",
        "top_vendors_toronto",
        "bids_received",
        "organizations",
        "growth_chart",
        "contract_growth",
        "contracts",
    ]
)


def contract_sections(db):
    if not db.has("core.contracts"):
        return {"contract_stats": [], **EMPTY_CONTRACTS}
    window = windows(db)
    levels = [level for level in LEVELS if level in db.contract_years]
    yearly = {level: {} for level in levels}  # {level: {year: {method: row}}}
    for row in db.rows("contracts_by_year"):
        level, start = row["level"], row["year_start"]
        if (
            level in yearly
            and start <= db.contract_years[level]["complete"]
            and start.year >= CONTRACTS_FROM.year
        ):
            yearly[level].setdefault(start, {})[row["method"]] = row
    yearly["toronto"] = {
        start: row for start, row in yearly.get("toronto", {}).items() if start >= CITY_CONTRACTS_FROM
    }

    # Both governments start in the same year, so the two charts share one time axis.
    method = {
        level: {start: row for start, row in years.items() if start.year >= METHOD_FROM.year}
        for level, years in yearly.items()
    }
    share_lines = {
        measure: {
            level: {
                start: found
                for start, row in years.items()
                if (found := method_share(row, "non_competitive", measure)) is not None
            }
            for level, years in method.items()
        }
        for measure in ("contracts", "value")
    }
    newest = max(method.get("federal", {}), default=None)

    def shares_chart(measure, subject):
        notice = method_share(method["federal"][newest], "advance_notice", measure) if newest else None
        return yearly_chart(
            share_lines[measure],
            "percent",
            method_refs(db, levels),
            lambda block: say.share_range(
                block, "federal", subject, ("awarded after an advance notice", notice)
            ),
        )

    grown = growth(db)
    all_refs = [ref for level in levels for ref in refs(db, level)]
    federal_refs = method_refs(db, [level for level in levels if level == "federal"])
    return {
        "contract_stats": contract_stats(db, yearly, window),
        "size_bands": size_bands(db, window),
        # Total dollars only: a per-person view would rank a city that buys for itself above
        # a federal government that mostly sends money on.
        "contracts_by_year": yearly_chart(
            {level: {start: total(row) for start, row in years.items()} for level, years in yearly.items()},
            "cad",
            all_refs,
            lambda block: say.year_on_year(
                block, "federal", "Federal contracts signed in {period} were worth {value}"
            ),
        ),
        "non_competitive_share": shares_chart(
            "value", "By value, the federal share awarded without competition"
        ),
        "non_competitive_share_by_count": shares_chart(
            "contracts", "By number, the federal share awarded without competition"
        ),
        "count_by_method": by_method(
            method.get("federal"), "contracts", "count", "federal contracts", federal_refs
        ),
        "value_by_method": by_method(
            method.get("federal"), "value", "cad", "federal contract value", federal_refs
        ),
        "top_vendors": top_vendors(db, "federal", window["first"], window["last"]),
        "top_vendors_toronto": top_vendors(db, "toronto", window["first_toronto"], window["last_toronto"]),
        "bids_received": bids(db, window),
        "organizations": organizations(db, window, levels),
        "growth_chart": growth_chart(grown),
        "contract_growth": grown,
        "contracts": largest(db, all_refs),
    }


def total(row, measure="value"):
    """All of a year's contracts, from {method: {contracts, value}}."""
    return sum(found[measure] for found in row.values())


def method_share(row, method, measure="value"):
    """One method's part of the contracts whose method is stated. None when none is."""
    stated = total(row, measure) - row.get("unknown", {}).get(measure, 0)
    return row.get(method, {}).get(measure, 0) / stated if stated > 0 else None


METHOD_CAVEAT = (
    "{method_unknown} In a contract after an advance notice, the supplier is named beforehand and others may object. The publisher "
    "lists these apart from both competitive and non-competitive contracts, and so do we. A few very large contracts can move a "
    "year's share a lot."
)


def yearly_chart(values, unit, sources, headline, **options):
    """One line per government from {level: {year start: value}}, in nominal terms."""
    lines = [(level, LEVEL_LABEL[level], level, years) for level, years in values.items()]
    block = time_series(lines, "year", unit, sources, **options)
    return titled(block, headline(block))


def by_method(years, measure, unit, subject, sources):
    """Contracts by how they were awarded, as parts of each year."""
    if not years:
        return None
    block = stacked(
        [
            (key, words, {start: row.get(key, {}).get(measure, 0) for start, row in years.items()})
            for key, words in METHODS.items()
        ],
        "year",
        sources,
        unit,
    )
    return titled(block, say.shares(block, subject))


def central_sections(db):
    """The central buying department's contracts, from a list of its own (CanadaBuys).

    Departments disclose many of the same contracts, so nothing here is added to the other blocks or
    put in one chart with them.
    """
    years = db.once(central_contracts)
    if not years:
        return dict.fromkeys(["central_share_by_count", "central_share", "central_count_by_method"])
    newest = max(years)
    sources = [db.ref(CENTRAL, year_end(newest))]

    def shares_chart(measure, subject):
        shares = {start: method_share(row, "non_competitive", measure) for start, row in years.items()}
        block = time_series([("federal", "Share", "federal", shares)], "year", "percent", sources)
        notice = method_share(years[newest], "advance_notice", measure)
        return titled(
            block, say.share_range(block, "federal", subject, ("awarded after an advance notice", notice))
        )

    return {
        "central_share_by_count": shares_chart(
            "contracts", "By number, the central buying department's share awarded without competition"
        ),
        "central_share": shares_chart(
            "value", "By value, the central buying department's share awarded without competition"
        ),
        "central_count_by_method": by_method(
            years, "contracts", "count", "the central buying department's contracts", sources
        ),
    }


def band_labels():
    def words(amount):
        return f"${amount / 1e6:,.0f} million" if amount >= 1e6 else f"${amount:,.0f}"

    edges = [words(edge) for edge in SIZE_BANDS]
    return [
        f"Under {edges[0]}",
        *(f"{low} to {high}" for low, high in pairwise(edges)),
        f"{edges[-1]} or more",
    ]


def size_bands(db, window):
    """Share of federal contracts and of their dollars by contract size."""
    found = {}
    params = {"first": window["first"], "last": window["last"], "edges": list(SIZE_BANDS)}
    for row in db.rows("contracts_size_bands", params):
        found[row["band"]] = row
    if not found:
        return None
    contracts = sum(row["contracts"] for row in found.values())
    value = sum(row["value"] for row in found.values())
    period = years_label(window["first"], window["last"])
    empty = {"contracts": 0, "value": 0, "non_competitive_value": 0, "advance_notice_value": 0}
    block = {
        "headline": None,
        "period_label": period,
        "wholes": [whole(value, period, "federal")],
        "rows": [
            {
                "label": label,
                "contracts": row["contracts"],
                "value": cad(row["value"]),
                "non_competitive_value": cad(row["non_competitive_value"]),
                "advance_notice_value": cad(row["advance_notice_value"]),
                "contract_share": share(row["contracts"], contracts),
                "value_share": share(row["value"], value),
            }
            for band, label in enumerate(band_labels())
            for row in [found.get(band, empty)]
        ],
        "sources": refs(
            db,
            "federal",
            f"Entries with no positive value are left out. A deal held jointly by two suppliers can be listed once under each, and then "
            f"counts twice. {small_contracts_words(db)}".strip(),
        ),
    }
    return titled(block, say.size_bands(block))


def small_contracts_words(db):
    """What the chart by size cannot show: the publisher gives only totals at $10,000 and under."""
    rows = small_contracts(db)
    if not rows:
        return ""
    count, value = (sum(row[key] or 0 for row in rows) for key in ("contracts", "amount"))
    return (
        f"Purchases of $10,000 or less are not in the chart: {count:,} of them, worth {say.money(value)}, "
        f"in {year_label(rows[0]['year_start'])}."
    )


def small_contracts_table(db):
    rows = small_contracts(db)
    if not rows:
        return None
    return table(
        [
            {
                "fiscal_year": year_label(row["year_start"]),
                "organization": row["organization"],
                "contracts": row["contracts"],
                "value": cad(row["amount"]),
                "card_share": share(row["cards"], row["contracts"]),
            }
            for row in rows
        ],
        [db.ref("federal.small_contracts", year_end(rows[0]["year_start"]))],
    )


def method_refs(db, levels):
    result = []
    if "federal" in levels:
        result += refs(db, "federal", METHOD_CAVEAT)
    if "toronto" in levels:
        result += refs(
            db,
            "toronto",
            "Shares compare the City's two published lists of contracts. The City and the federal government "
            "publish contracts above different amounts, so compare each line with itself over time.",
        )
    return result


def contract_stats(db, yearly, window):
    result = []
    years = yearly.get("federal", {})
    if years:
        now = max(years)
        before = year_after(now, -1)
        row, old = years[now], years.get(before, {})
        source = refs(db, "federal")[0]
        label, prior = year_label(now), year_label(before)

        def nc(found):
            return share(method_share(found, "non_competitive")) if found else None

        whole_year = [whole(total(row), label, "federal")]
        result += [
            stat(
                "value",
                "Federal contracts signed",
                cad(total(row)),
                "cad",
                label,
                source,
                cad(total(old)) if old else None,
                prior,
            ),
            stat(
                "non_competitive",
                "Federal value awarded without competition",
                nc(row),
                "percent",
                label,
                source,
                nc(old),
                prior,
                wholes=whole_year,
            ),
        ]
        grown = db.rows("contracts_growth_totals", {"last": now})[0]
        if grown["at_award"]:
            result.append(
                stat(
                    "growth",
                    "Growth of federal contracts after award",
                    share(grown["now"] - grown["at_award"], grown["at_award"]),
                    "percent",
                    f"Signed {years_label(METHOD_FROM, now)}",
                    source,
                    wholes=[whole(grown["at_award"], "value at award", "federal")],
                )
            )
        if db.has("raw.federal_contracts"):
            former = db.rows(
                "contracts_former_public_servants", {"first": window["first"], "last": window["last"]}
            )[0]
            result.append(
                stat(
                    "former_public_servants",
                    "Federal contracts to former public servants on a pension",
                    former["contracts"],
                    "count",
                    years_label(window["first"], window["last"]),
                    db.ref(FEDERAL, db.contract_years["federal"]["through"], "As declared by the vendor."),
                )
            )
    city = {start: total(row) for start, row in yearly.get("toronto", {}).items()}
    return result + compared_stat(
        "toronto_value", "Toronto contracts awarded", "cad", city, lambda _: refs(db, "toronto")[0]
    )


def top_vendors(db, level, first, last):
    if level not in db.contract_years:
        return None
    scope = {"level": level, "first": first, "last": last}
    unnamed = db.rows(
        "names_missing",
        scope,
        table="contracts",
        column="vendor",
        amount="value",
        scope="level = $level AND year_start BETWEEN $first AND $last",
    )
    rows = [
        bar(
            row["vendor"],
            cad(row["value"]),
            level,
            counted(row["contracts"], "contract"),
        )
        for row in db.rows("contracts_top_vendors", scope)
        if row["value"] and row["value"] > 0
    ]
    caveat = (
        "Spelling variants of a name are combined; "
        "subsidiaries are not. Defence shipbuilding and aircraft contracts dominate the list."
        if level == "federal"
        else ""
    )
    block = ranked(
        rows,
        "cad",
        years_label(first, last),
        refs(db, level, caveat),
        not_named=unnamed_bars(unnamed, "contract"),
    )
    text = f"{{name}} holds {{value}} in {GOVERNMENTS[level].mid_name} contracts signed {{period}}, the most of any vendor"
    return titled(block, say.top_bar(block, text))


def bids(db, window):
    if "federal" not in db.contract_years:
        return None
    counts = {
        row["label"]: row["contracts"]
        for row in db.rows("contracts_bids", {"first": window["first"], "last": window["last"]})
    }
    missing = counts.pop(NOT_STATED, None)
    order = ["One bid", "Two bids", "Three bids", "Four or more bids"]
    block = ranked(
        [bar(label, counts.get(label, 0)) for label in order] if counts else [],
        "count",
        years_label(window["first"], window["last"]),
        refs(
            db,
            "federal",
            "Competitive contracts only. Departments often leave the number blank or enter zero, so the true "
            "share with one bid is not known. Buying from a pre-qualified supplier list can also be recorded as one bid.",
        ),
        apart=bar(NOT_STATED, missing) if missing else None,
    )
    return titled(block, say.bids(block))


def organizations(db, window, levels):
    rows = [row for row in db.rows("contracts_by_organization", window) if row["value"] >= 1e6]
    label = years_label(window["first"], window["last"])
    return table(
        [
            {
                "level": row["level"],
                **named(row, "organization"),
                "contracts": row["contracts"],
                "value": cad(row["value"]),
                "non_competitive_share": share(row["nc_value"])
                if row["nc_value"] is not None
                else (0.0 if row["nc_count"] == 0 else None),
                "non_competitive_share_by_count": share(row["nc_count"]),
                "advance_notice_share": share(row["notice_value"]),
                "top3_vendor_share": share(row["top3_share"]),
                "top_vendor": row["top_vendor"],
                "growth": share(row["growth"]),
            }
            for row in rows
        ],
        [
            ref
            for level in levels
            for ref in refs(
                db,
                level,
                f"Contracts signed {label}. Growth compares the value now with the value at award. Vendors' shares are of the contracts "
                "that name a vendor."
                if level == "federal"
                else f"Contracts signed {years_label(window['first_toronto'], window['last_toronto'])}. Divisions that were "
                "renamed appear under each name. Changes after award are not published.",
            )
        ][:2],
    )


def growth(db):
    if "federal" not in db.contract_years:
        return None
    rows = db.rows(
        "contracts_growth", {"min_original": MIN_ORIGINAL, "min_increase": MIN_INCREASE, "row_limit": 300}
    )
    return table(
        [
            {
                "level": row["level"],
                "contract_id": row["contract_id"],
                **named(row, "organization"),
                **named(row, "vendor"),
                "description": row["description"],
                "contract_date": iso(row["contract_date"]),
                "original_value": cad(row["original_value"]),
                "value": cad(row["value"]),
                "increase": cad(row["increase"]),
                "growth": share(row["growth"]),
            }
            for row in rows
        ],
        refs(
            db,
            "federal",
            f"Federal contracts signed since {METHOD_FROM:%B %Y} worth ${MIN_ORIGINAL:,} or more at award that at least doubled and rose by "
            f"${MIN_INCREASE:,} or more. Many were signed as a small first phase with the rest planned from the start. One agreement "
            "held by two suppliers can appear twice.",
        ),
        rows[0]["total_rows"] if rows else 0,
    )


def growth_chart(grown):
    """The largest increases, with the value at award and now."""
    if not grown:
        return None
    block = {
        "headline": None,
        "start_label": "Value at award",
        "end_label": "Value now",
        "rows": [
            {
                "label": row["vendor"] or row["vendor_missing"],
                "note": ", ".join(filter(None, [row["organization"], f"signed {row['contract_date'][:4]}"])),
                "start": row["original_value"],
                "end": row["value"],
            }
            for row in grown["rows"][:20]
        ],
        "sources": grown["sources"],
    }
    return titled(block, say.growth(block, grown["total_rows"]))


def largest(db, all_refs):
    db.setup("possible_duplicates")
    count = db.con.execute("SELECT count(*) FROM contracts").fetchone()[0]
    return table(
        [
            {
                "level": row["level"],
                "contract_id": row["contract_id"],
                **named(row, "organization"),
                **named(row, "vendor"),
                "description": row["description"],
                "contract_date": iso(row["contract_date"]),
                "value": cad(row["value"]),
                "original_value": cad(row["original_value"]),
                "procurement_method": row["procurement_method"],
                "number_of_bids": row["number_of_bids"] or None,
                "possible_duplicate_of": row["possible_duplicate_of"],
            }
            for row in db.rows("contracts_largest")
        ],
        all_refs,
        count,
    )


RANK_HEADLINES = {
    "grants_by_organization": "{name} agreed to {value} in grants, {period}, the most of any department",
    "grants_by_program": "{name} is the largest program, at {value} in grants, {period}",
    "grants_by_recipient_type": "The largest group of recipients is “{name}”, at {value}, {period}",
    "top_recipients": "{name} was promised {value} in grants, {period}, the most of any named recipient",
}


def grant_sections(db):
    empty = dict.fromkeys(
        [
            "grants_by_year",
            "grants_by_organization",
            "grants_by_program",
            "grants_by_recipient_type",
            "top_recipients",
            "batch_reports",
            "batch_programs",
            "grants",
        ]
    )
    if not db.has("core.grants"):
        return {"grant_stats": [], **empty}
    federal, city = FEDERAL_GRANTS, "toronto.community_grants"
    complete_from = INCOMPLETE_BEFORE[federal]
    # Departments report grants and contracts together, so both end with the same complete year.
    last = db.contract_years.get("federal", {}).get("complete")
    yearly = {"federal": {}, "toronto": {}}
    for row in db.rows("grants_by_year", {"last_day": db.last_day}):
        complete = last if row["level"] == "federal" else None
        if (
            row["level"] in yearly
            and row["year_start"].year >= CONTRACTS_FROM.year
            and (not complete or row["year_start"] <= complete)
        ):
            yearly[row["level"]][row["year_start"]] = row["value"]
    if not yearly["federal"]:
        last = None
    elif not last:
        last = max(yearly["federal"])
    period = {"first": complete_from, "last": last} if last else None

    def federal_ref(caveat=None):
        return db.ref(federal, year_end(last), caveat)

    ranks = {}
    db.setup("named")
    # Agreements without a name to rank them by, for the two rankings of names.
    unnamed = {
        column: db.rows(
            "names_missing",
            period,
            table="named_grants",
            column=column,
            amount="value",
            scope=GRANTS_OF_PERIOD,
        )
        for column in ("recipient", "program")
        if period
    }
    for key, column, caveat in (
        ("grants_by_organization", "organization", None),
        (
            "grants_by_program",
            "program",
            "Program names as published. One program can appear under several names.",
        ),
        (
            "grants_by_recipient_type",
            "recipient_type",
            "“Not stated” means the department left the type blank.",
        ),
        (
            "top_recipients",
            "recipient",
            "Names as published: a province can appear as several ministries. Battery plant amounts are production subsidies "
            "paid only if the plants produce.",
        ),
    ):
        rows = db.rows("grants_top", period, column=column) if period else []
        ranks[key] = (
            ranked(
                [
                    bar(
                        row["label"],
                        cad(row["value"]),
                        None,
                        counted(row["grants"], "agreement"),
                    )
                    for row in rows
                    if row["value"] > 0
                ],
                "cad",
                years_label(complete_from, last),
                [federal_ref(caveat)],
                not_named=unnamed_bars(unnamed.get(column, []), "agreement"),
            )
            if rows
            else None
        )
        ranks[key] = titled(ranks[key], say.top_bar(ranks[key], RANK_HEADLINES[key]))
    grant_stats = compared_stat(
        "grants",
        "Federal grants and contributions agreed",
        "cad",
        yearly["federal"],
        lambda _: federal_ref(),
    )
    db.setup("possible_duplicates")
    sources = ([federal_ref()] if last else []) + (
        [db.ref(city, year_end(max(yearly["toronto"])))] if yearly["toronto"] else []
    )
    count = db.con.execute("SELECT count(*) FROM core.grants").fetchone()[0]
    return {
        "grant_stats": grant_stats,
        "grants_by_year": yearly_chart(
            yearly,
            "cad",
            sources,
            lambda block: say.year_on_year(
                block, "federal", "Federal grants agreed in {period} were worth {value}"
            ),
            incomplete_before=complete_from if last else None,
            incomplete_series="federal",  # the City's list has no such gap
        ),
        **ranks,
        **batch_reports(db, period, federal_ref),
        "grants": table(
            [
                {
                    "level": row["level"],
                    "grant_id": row["grant_id"],
                    "organization": row["organization"],
                    "program": row["program"],
                    **named(row, "recipient"),
                    "recipient_province": row["recipient_province"],
                    "agreement_date": iso(row["agreement_date"]),
                    "value": cad(row["value"]),
                    "possible_duplicate_of": row["possible_duplicate_of"],
                }
                for row in db.rows("grants_largest")
            ],
            sources,
            count,
        ),
    }


def batches(db, first, last):
    """Federal grants that are one entry for many recipients, by department, program and year."""
    db.setup("named")
    return db.rows("grants_batches", {"first": first, "last": last})


def batch_reports(db, period, federal_ref):
    """What departments report without saying who got it one by one: by year, and by program."""
    rows = batches(db, **period) if period else []
    if not rows:
        return {"batch_reports": None, "batch_programs": None}
    totals, years = defaultdict(float), defaultdict(lambda: defaultdict(float))
    programs = defaultdict(list)
    for row in rows:
        totals[row["organization"]] += row["value"]
        programs[row["organization"], row["program"]].append(row)
    largest = sorted(totals, key=lambda name: (-totals[name], name))[:BATCH_LINES]
    for row in rows:
        years[row["organization"] if row["organization"] in largest else None][row["year_start"]] += row[
            "value"
        ]
    lines = [(f"department_{place}", name, years[name]) for place, name in enumerate(largest, 1)]
    if None in years:
        lines.append(("other", "Other departments", years[None]))
    block = stacked(lines, "year", [federal_ref()])
    label = years_label(period["first"], period["last"])
    return {
        "batch_reports": titled(
            block, say.batch_reports(sum(row["entries"] for row in rows), totals, largest[0], label)
        ),
        "batch_programs": table(
            [
                {
                    "organization": organization,
                    "program": program,
                    "years": year_ranges(row["year_start"] for row in found),
                    "entries": sum(row["entries"] for row in found),
                    "value": cad(sum(row["value"] for row in found)),
                }
                for (organization, program), found in sorted(
                    programs.items(), key=lambda item: (-sum(row["value"] for row in item[1]), item[0])
                )
            ],
            [federal_ref()],
        ),
    }


def batch_notes(db):
    """What a batch report is, and the years in which the department with most of them has none."""
    first = INCOMPLETE_BEFORE[FEDERAL_GRANTS]
    last = db.contract_years.get("federal", {}).get("complete")
    rows = batches(db, first, last) if last and db.has("core.grants") else []
    if not rows:
        return []
    found = [
        note(
            "What a batch report is",
            "The Treasury Board lets departments report many small awards as one, for example where the recipients’ personal information "
            "may not be published. The name reads “batch report” and the amount is the total for all of them. The file does not say how many "
            "they are.",
            "batch_reports",
            source=BATCH_RULES,
        )
    ]
    totals = defaultdict(float)
    for row in rows:
        totals[row["organization"]] += row["value"]
    top = max(sorted(totals), key=lambda name: totals[name])
    days = {row["year_start"] for row in rows if row["organization"] == top}
    absent = [day for day in all_starts(dict.fromkeys(days), "year") if day not in days]
    if absent:
        text = (
            f"The file has no batch report of {top} for {say.and_list([year_label(day) for day in absent])}, though it has them for the years before "
            "and after. The figure for that time is probably too low."
        )
        found += [note("A gap in the file", text, about) for about in ("batch_reports", "grants_by_year")]
    return found


def program_notes(db):
    """How many programs were read from the description, in the years of the ranking of programs."""
    last = db.contract_years.get("federal", {}).get("complete")
    if not last or not db.has("core.grants"):
        return []
    text = programs_read(db, GRANTS_OF_PERIOD, {"first": INCOMPLETE_BEFORE[FEDERAL_GRANTS], "last": last})
    explained = f"{text} Agreements without a program are in every total. A description that only mentions a program is not taken for one."
    title = "Some program names were read from the description"
    return [note(title, explained, "grants_by_program")] if text else []


def consulting(db):
    values = {row["year_start"]: row["amount"] for row in db.rows("consulting_by_year")}
    if not values:
        return None
    source = db.ref("toronto.consulting", year_end(max(values)), extra=real_caveat(db, "toronto"))
    block = time_series([("toronto", "Toronto", "toronto", values)], "year", "cad", [source], db)
    return titled(block, say.year_on_year(block, "toronto", "Toronto paid consultants {value} in {period}"))


def notes(db):
    result = [
        note(
            "These are promises, not payments",
            "Do not add contracts or grants to government spending.",
        ),
        note(
            "Some contracts are missing a value at award",
            "Growth after award is worked out only where both figures were published.",
            "growth_chart",
        ),
        note(
            "Some grants and contracts may be listed twice",
            "Records that share their organization, name, day and amount under different references are marked. Nothing in the files "
            "proves that they are one agreement, so all are counted. They are listed at the foot of the page.",
            "grants",
        ),
        note(
            "Grants before 2018 are incomplete",
            "The jump in federal grants around 2018 is mostly better reporting, not new spending.",
            "grants_by_year",
        ),
        note(
            "Ontario has no contract list here",
            "Ontario publishes yearly payments to its suppliers, not contracts. See the Ontario page.",
        ),
    ]
    if db.has("core.contracts"):
        if db.con.execute(
            "SELECT 1 FROM core.contracts WHERE contract_id = '5601860721' AND value = 605322700"
        ).fetchone():
            result.insert(
                1,
                note(
                    "One very large Toronto award is unconfirmed",
                    "The City's list shows $605,322,700 for the Highland Creek treatment "
                    "plant, dated October 2026, its largest award on record. We have not found a council report that confirms it.",
                    "top_vendors_toronto",
                ),
            )
        db.setup("suspect_awards")
        errors = db.con.execute(
            "SELECT s.vendor, s.year, s.value FROM suspect_awards s SEMI JOIN core.contracts c "
            "ON c.contract_id = s.contract_id AND c.value = s.value ORDER BY s.year, s.vendor"
        ).fetchall()
        if errors:
            listed = "; ".join(
                f"{vendor.rstrip('.')}, {year}, ${value:,.0f}" for vendor, year, value in errors
            )
            result.insert(
                1,
                note(
                    "Three Toronto amounts are left out"
                    if len(errors) == 3
                    else "Some Toronto amounts are left out",
                    f"They look like typing errors, probably a missing decimal point: {listed}. They are not in any total or list on this site.",
                    "top_vendors_toronto",
                ),
            )
    return result + batch_notes(db) + program_notes(db)
