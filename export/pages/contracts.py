"""contracts.json: contracts and grants.

Contract and grant values are commitments. They are never added to spending.
"""

from datetime import date

from export.common import (
    LEVEL_LABEL,
    bar,
    cad,
    iso,
    note,
    ranked,
    share,
    source_ref,
    stacked,
    stat,
    table,
    time_series,
    year_after,
    year_end,
    year_label,
    years_label,
)
from export.pages.spending import real_caveat

FEDERAL = "federal.contracts"
CITY = "toronto.awarded_contracts"
CITY_SOLE = "toronto.non_competitive_contracts"
# The award method is mostly unknown before this fiscal year, so no share starts earlier.
METHOD_FROM = date(2017, 4, 1)
FIRST_YEAR = date(2010, 4, 1)
# Rankings cover this many complete years.
WINDOW = 5
GRANTS_FROM = date(2018, 4, 1)
MIN_ORIGINAL, MIN_INCREASE = 100_000, 1_000_000


def windows(db):
    """First and last year of the ranking window, for both governments."""
    years = db.contract_years
    result = {}
    if "federal" in years:
        result["last"] = years["federal"]["complete"]
        result["first"] = year_after(result["last"], 1 - WINDOW)
    if "toronto" in years:
        result["last_toronto"] = years["toronto"]["complete"]
        result["first_toronto"] = year_after(result["last_toronto"], 1 - WINDOW)
    # A government that is not loaded yet gets a harmless placeholder for the shared queries.
    for key in ("first", "last", "first_toronto", "last_toronto"):
        result.setdefault(key, date(1900, 1, 1))
    return result


def refs(db, level, caveat=None):
    through = db.contract_years[level]["through"]
    if level == "federal":
        return [source_ref(FEDERAL, through, caveat)]
    return [source_ref(CITY, through, caveat), source_ref(CITY_SOLE, through)]


def contracts(db):
    result = {**contract_sections(db), **grant_sections(db)}
    contract_stats, grant_stats = result.pop("contract_stats"), result.pop("grant_stats")
    return {"stats": contract_stats + grant_stats, **result, "consulting": consulting(db), "notes": notes(db)}


EMPTY_CONTRACTS = dict.fromkeys(
    [
        "contracts_by_year",
        "non_competitive_share",
        "value_by_method",
        "top_vendors",
        "top_vendors_toronto",
        "bids_received",
        "organizations",
        "contract_growth",
        "contracts",
    ]
)


def contract_sections(db):
    if not db.has("core.contracts"):
        return {"contract_stats": [], **EMPTY_CONTRACTS}
    window = windows(db)
    levels = [level for level in ("federal", "toronto") if level in db.contract_years]
    yearly = {level: {} for level in levels}
    for row in db.rows("contracts_by_year"):
        level, start = row["level"], row["year_start"]
        if (
            level in yearly
            and start <= db.contract_years[level]["complete"]
            and start.year >= FIRST_YEAR.year
        ):
            yearly[level][start] = row
    # The City's list only became complete in 2012, its sole-source list in 2014.
    yearly["toronto"] = {start: row for start, row in yearly.get("toronto", {}).items() if start.year >= 2012}

    by_year = [
        (level, LEVEL_LABEL[level], level, {start: row["value"] for start, row in yearly[level].items()})
        for level in levels
    ]
    method = {
        "federal": {s: r for s, r in yearly.get("federal", {}).items() if s >= METHOD_FROM},
        "toronto": {s: r for s, r in yearly.get("toronto", {}).items() if s.year >= 2014},
    }
    shares = [
        (
            level,
            LEVEL_LABEL[level],
            level,
            {
                start: (row["non_competitive"] or 0) / (row["value"] - (row["unknown"] or 0))
                for start, row in method[level].items()
            },
        )
        for level in levels
        if method[level]
    ]
    all_refs = [ref for level in levels for ref in refs(db, level)]
    return {
        "contract_stats": contract_stats(db, yearly, window),
        "contracts_by_year": time_series(
            by_year,
            "year",
            "cad",
            [{**all_refs[0], "caveat": f"{all_refs[0]['caveat']} {real_caveat(db, *levels)}"}, *all_refs[1:]],
            db,
        ),
        "non_competitive_share": time_series(shares, "year", "percent", method_refs(db, levels, method)),
        "value_by_method": stacked(
            [
                (key, words, {start: row[key] for start, row in method["federal"].items()})
                for key, words in (
                    ("competitive", "Competitive"),
                    ("non_competitive", "Non-competitive"),
                    ("unknown", "Not stated"),
                )
            ],
            "year",
            refs(db, "federal", METHOD_CAVEAT),
        )
        if method["federal"]
        else None,
        "top_vendors": top_vendors(db, "federal", window["first"], window["last"]),
        "top_vendors_toronto": top_vendors(db, "toronto", window["first_toronto"], window["last_toronto"]),
        "bids_received": bids(db, window),
        "organizations": organizations(db, window, levels),
        "contract_growth": growth(db),
        "contracts": largest(db, all_refs),
    }


METHOD_CAVEAT = (
    "Starts in 2017–18 because the method is unknown for 40–50% of contracts in most earlier years. Advance contract award notices, "
    "where a supplier is named in advance but others may object, count as non-competitive here; federal policy may treat them as "
    "competitive. A few very large contracts can move a year's share a lot."
)


def method_refs(db, levels, method):
    result = []
    if "federal" in levels:
        result += refs(db, "federal", METHOD_CAVEAT)
    if "toronto" in levels:
        result += refs(
            db,
            "toronto",
            "Shares compare the City's two published lists. The non-competitive list starts part-way through "
            "2013, so shares start in 2014.",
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

        def nc(r):
            return share(r["non_competitive"] or 0, r["value"] - (r["unknown"] or 0)) if r else None

        result += [
            stat(
                "value",
                "Federal contracts signed",
                cad(row["value"]),
                "cad",
                label,
                source,
                cad(old.get("value")),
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
            ),
        ]
        total = db.rows("contracts_growth_totals", {"last": now})[0]
        if total["at_award"]:
            result.append(
                stat(
                    "growth",
                    "Growth of federal contracts after award",
                    share(total["now"] - total["at_award"], total["at_award"]),
                    "percent",
                    f"Signed {years_label(METHOD_FROM, now)}",
                    source,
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
                    source_ref(
                        FEDERAL, db.contract_years["federal"]["through"], "As declared by the vendor."
                    ),
                )
            )
    city = yearly.get("toronto", {})
    if city:
        now = max(city)
        before = year_after(now, -1)
        result.append(
            stat(
                "toronto_value",
                "Toronto contracts awarded",
                cad(city[now]["value"]),
                "cad",
                year_label(now),
                refs(db, "toronto")[0],
                cad(city[before]["value"]) if before in city else None,
                year_label(before),
            )
        )
    return result


def top_vendors(db, level, first, last):
    if level not in db.contract_years:
        return None
    rows = db.rows("contracts_top_vendors", {"level": level, "first": first, "last": last})
    rows = [
        bar(
            row["vendor"],
            cad(row["value"]),
            level,
            f"{row['contracts']:,} contract{'s' if row['contracts'] != 1 else ''}",
        )
        for row in rows
        if row["value"] and row["value"] > 0
    ]
    caveat = (
        "Full value of contracts signed in these years, even if they run for decades. Spelling variants of a name are combined; "
        "subsidiaries are not. Defence shipbuilding and aircraft contracts dominate the list."
        if level == "federal"
        else "Award ceilings, not payments. Three amounts that look like typing errors are left out; see the note above."
    )
    return ranked(rows, "cad", years_label(first, last), refs(db, level, caveat))


def bids(db, window):
    if "federal" not in db.contract_years:
        return None
    rows = db.rows("contracts_bids", {"first": window["first"], "last": window["last"]})
    return ranked(
        [bar(row["label"], row["contracts"]) for row in rows],
        "count",
        years_label(window["first"], window["last"]),
        refs(
            db,
            "federal",
            "Competitive contracts only. Departments often leave the number blank or enter zero, so the true "
            "share with one bid is not known. Buying from a pre-qualified supplier list can also be recorded as one bid.",
        ),
    )


def organizations(db, window, levels):
    rows = [row for row in db.rows("contracts_by_organization", window) if row["value"] >= 1e6]
    label = years_label(window["first"], window["last"])
    return table(
        [
            {
                "level": row["level"],
                "organization": row["organization"],
                "contracts": row["contracts"],
                "value": cad(row["value"]),
                "non_competitive_share": share(row["nc_value"])
                if row["nc_value"] is not None
                else (0.0 if row["nc_count"] == 0 else None),
                "non_competitive_share_by_count": share(row["nc_count"]),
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
                f"Contracts signed {label}. Growth compares the value now with the value at award."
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
                "organization": row["organization"],
                "vendor": row["vendor"],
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
            f"Federal contracts signed since April 2017 worth ${MIN_ORIGINAL:,} or more at award that at least doubled and rose by "
            f"${MIN_INCREASE:,} or more. Many were signed as a small first phase with the rest planned from the start. One agreement "
            "held by two suppliers can appear twice.",
        ),
        rows[0]["total_rows"] if rows else 0,
    )


def largest(db, all_refs):
    total = db.con.execute("SELECT count(*) FROM contracts").fetchone()[0]
    return table(
        [
            {
                "level": row["level"],
                "contract_id": row["contract_id"],
                "organization": row["organization"],
                "vendor": row["vendor"],
                "description": row["description"],
                "contract_date": iso(row["contract_date"]),
                "value": cad(row["value"]),
                "original_value": cad(row["original_value"]),
                "procurement_method": row["procurement_method"],
                "number_of_bids": row["number_of_bids"] or None,
            }
            for row in db.rows("contracts_largest")
        ],
        all_refs,
        total,
    )


def grant_sections(db):
    empty = dict.fromkeys(
        [
            "grants_by_year",
            "grants_by_organization",
            "grants_by_program",
            "grants_by_recipient_type",
            "top_recipients",
            "grants",
        ]
    )
    if not db.has("core.grants"):
        return {"grant_stats": [], **empty}
    federal, city = "federal.grants", "toronto.community_grants"
    last = db.contract_years.get("federal", {}).get("complete")
    yearly = {"federal": {}, "toronto": {}}
    for row in db.rows("grants_by_year"):
        complete = last if row["level"] == "federal" else None
        if (
            row["level"] in yearly
            and row["year_start"].year >= 2010
            and (not complete or row["year_start"] <= complete)
        ):
            yearly[row["level"]][row["year_start"]] = row["value"]
    if not yearly["federal"]:
        last = None
    period = {"first": GRANTS_FROM, "last": last} if last else None

    def federal_ref(caveat=None):
        return source_ref(federal, year_end(last), caveat)

    ranks = {}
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
            "paid only if the plants produce. Yearly batch totals for unnamed people are left out.",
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
                        f"{row['grants']:,} agreement{'s' if row['grants'] != 1 else ''}",
                    )
                    for row in rows
                    if row["value"] > 0
                ],
                "cad",
                years_label(GRANTS_FROM, last),
                [federal_ref(caveat)],
            )
            if rows
            else None
        )
    grant_stats = []
    if last:
        before = year_after(last, -1)
        grant_stats.append(
            stat(
                "grants",
                "Federal grants and contributions agreed",
                cad(yearly["federal"].get(last)),
                "cad",
                year_label(last),
                federal_ref(),
                cad(yearly["federal"].get(before)),
                year_label(before),
            )
        )
    sources = ([federal_ref()] if last else []) + (
        [source_ref(city, year_end(max(yearly["toronto"])))] if yearly["toronto"] else []
    )
    total = db.con.execute("SELECT count(*) FROM core.grants").fetchone()[0]
    return {
        "grant_stats": grant_stats,
        "grants_by_year": time_series(
            [(level, LEVEL_LABEL[level], level, values) for level, values in yearly.items() if values],
            "year",
            "cad",
            sources,
        ),
        **ranks,
        "grants": table(
            [
                {
                    "level": row["level"],
                    "grant_id": row["grant_id"],
                    "organization": row["organization"],
                    "program": row["program"],
                    "recipient": row["recipient"],
                    "recipient_province": row["recipient_province"],
                    "agreement_date": iso(row["agreement_date"]),
                    "value": cad(row["value"]),
                }
                for row in db.rows("grants_largest")
            ],
            sources,
            total,
        ),
    }


def consulting(db):
    values = {row["year_start"]: row["amount"] for row in db.rows("consulting_by_year")}
    if not values:
        return None
    source = source_ref("toronto.consulting", year_end(max(values)))
    source["caveat"] += " " + real_caveat(db, "toronto")
    return time_series([("toronto", "Toronto", "toronto", values)], "year", "cad", [source], db)


def notes(db):
    result = [
        note(
            "These are promises, not payments",
            "A contract or grant counts at its full value in the year it was signed, even when the "
            "money goes out over decades. Do not add these figures to government spending.",
        ),
        note(
            "Some contracts are missing a value at award",
            "Growth after award is worked out only where both figures were published.",
        ),
        note(
            "Grants before 2018 are incomplete",
            "The jump in federal grants around 2018 is mostly better reporting, not new spending.",
        ),
        note(
            "Ontario has no contract list here",
            "Ontario publishes yearly payments to its suppliers, not contracts, and that file is "
            "not loaded yet."
            if not db.has("core.payments")
            or not db.con.execute("SELECT 1 FROM core.payments WHERE level = 'ontario' LIMIT 1").fetchone()
            else "Ontario publishes yearly payments to its suppliers, not contracts. See the Ontario page.",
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
                ),
            )
    return result
