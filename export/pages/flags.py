"""flags.json: patterns worth a closer look.

A flag is a rule applied to published figures. It is a prompt to ask questions, not proof
of waste. Every rule's threshold is in RULES, is shown beside the flag on the site, and was
chosen to give a readable number of flags, not from any official standard.
"""

from datetime import date

from export.common import (
    LEVEL_LABEL,
    bar,
    cad,
    note,
    ranked,
    share,
    source_ref,
    table,
    time_series,
    year_label,
    years_label,
)
from export.pages import spending as sp
from export.pages.contracts import MIN_ORIGINAL, refs, windows

MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]
RULES = {
    "under": 0.25,
    "over": 0.25,
    "min_budget": 50e6,  # program spending against budget
    "lapsed_department": 0.2,
    "min_authority": 100e6,  # department money left unspent
    "sole_source": 0.5,
    "top3": 0.7,
    "consulting": 0.25,  # shares of contract value
    "min_contract_value": 50e6,
    "min_contracts": 50,  # size an organization needs to be tested
    "growth": 2.0,
    "min_growth_dollars": 10e6,  # value rose by 200% (tripled) and $10M
    "year_end": 0.2,
    "min_records": 50,
    "min_card_value": 250e3,  # share in the last month of the year
    "missed_targets": 0.5,
    "min_targets": 10,
    "months_late": 12,  # past an infrastructure project's target date
}
PROMPT = "A flag is a prompt for a closer look, not proof of waste."
KIND_LABEL = {
    "lapsed_budget": "Underspent budget",
    "overspent_budget": "Over budget",
    "sole_source": "High sole-source share",
    "contract_growth": "Contract grew after award",
    "vendor_concentration": "Few vendors",
    "consultant_reliance": "Heavy consultant use",
    "year_end_spike": "Year-end spike",
    "missed_target": "Missed targets",
    "capital_delay": "Project past its target date",
}


def flags(db):
    rows, sources = [], {}

    def add(
        kind,
        level,
        organization,
        subject,
        period,
        value,
        threshold,
        amount,
        explanation,
        url=None,
        unit="percent",
    ):
        parts = (kind, level, organization, subject or "", period)
        rows.append(
            {
                "flag_id": "|".join(parts),
                "kind": kind,
                "level": level,
                "organization": organization,
                "subject": subject,
                "period_label": period,
                "metric_value": share(value) if unit == "percent" else value,
                "metric_unit": unit,
                "threshold": threshold,
                "amount": cad(amount),
                "explanation": explanation,
                "url": url,
            }
        )

    budget_flags(db, add, sources)
    contract_rows = []
    if db.has("core.contracts"):
        contract_rows = contract_flags(db, add)
        for level in db.contract_years:
            for ref in refs(db, level):
                sources.setdefault(ref["name"], ref)
    target_flags(db, add, sources)
    late_project_flags(db, add, sources)

    rows.sort(key=lambda row: (-(row["amount"] or 0), row["flag_id"]))
    seen = {}
    for row in rows:  # two contracts can share every label
        seen[row["flag_id"]] = seen.get(row["flag_id"], 0) + 1
        if seen[row["flag_id"]] > 1:
            row["flag_id"] += f"|{seen[row['flag_id']]}"
    references = [
        {**ref, "caveat": f"{PROMPT} {ref['caveat'] or ''}".strip()} if i == 0 else ref
        for i, ref in enumerate(sources.values())
    ]
    counts = {}
    for row in rows:
        counts[row["kind"]] = counts.get(row["kind"], 0) + 1
    return {
        "counts_by_kind": ranked(
            [
                bar(KIND_LABEL[kind], n)
                for kind, n in sorted(counts.items(), key=lambda item: (-item[1], item[0]))
            ],
            "count",
            "Newest complete year of each source",
            references,
        )
        if rows
        else None,
        "sole_source_by_organization": sole_source_chart(db, contract_rows),
        "monthly_contract_value": monthly_value(db),
        "flags": table(rows[:2000], references, len(rows)),
        "month_profile": month_profile(db),
        "notes": NOTES,
    }


# --- Budgets -------------------------------------------------------------------


def budget_flags(db, add, sources):
    words = {
        "authority": "approved spending authority",
        "budget": "original plan",
        "planned": "department's plan",
    }
    for level in ("federal", "ontario"):
        picked = sp.pick_source(db, level, sp.PROGRAM_SOURCES[level], need_actual=True)
        if not picked:
            continue
        source, year, _ = picked
        found = db.rows(
            "flags_programs",
            {
                "source": source,
                "fiscal_year": year["fiscal_year"],
                "min_budget": RULES["min_budget"],
                "under": RULES["under"],
                "over": RULES["over"],
            },
        )
        for row in found:
            change = row["actual"] / row["budget"] - 1
            kind = "lapsed_budget" if change < 0 else "overspent_budget"
            add(
                kind,
                level,
                row["organization"],
                row["program"],
                row["fiscal_year"],
                abs(change),
                RULES["under"],
                abs(row["actual"] - row["budget"]),
                f"Spending was {abs(change):.0%} {'below' if change < 0 else 'above'} the {words[year['budget_measure']]}: "
                f"{dollars(row['actual'])} against {dollars(row['budget'])}.",
            )
        if found:
            remember(sources, source, date(year["year_start"].year + 1, 3, 31))
    picked = sp.pick_source(db, "federal", sp.ORGANIZATION_SOURCES["federal"], need_actual=True)
    if picked and picked[1]["budget_measure"] == "authority":
        source, year, _ = picked
        for row in db.rows("organization_year", {"source": source, "fiscal_year": year["fiscal_year"]}):
            if (
                not row["budget"]
                or row["actual"] is None
                or row["budget"] < RULES["min_authority"]
                or row["organization"] == "Treasury Board Secretariat"
            ):
                continue
            left = 1 - row["actual"] / row["budget"]
            if left >= RULES["lapsed_department"]:
                add(
                    "lapsed_budget",
                    "federal",
                    row["organization"],
                    None,
                    year["fiscal_year"],
                    left,
                    RULES["lapsed_department"],
                    row["budget"] - row["actual"],
                    f"{left:.0%} of the money approved by the end of the year was not spent: {dollars(row['actual'])} of {dollars(row['budget'])}.",
                )
        remember(sources, source, date(year["year_start"].year + 1, 3, 31))


def remember(sources, source, as_of):
    from export.sources import SOURCES

    if source in SOURCES:
        ref = source_ref(source, as_of)
        sources.setdefault(ref["name"], ref)


def dollars(amount):
    size, word = (1e9, "billion") if abs(amount) >= 999.5e6 else (1e6, "million")
    return f"${amount / size:,.1f} {word}"


# --- Contracts -----------------------------------------------------------------


def contract_flags(db, add):
    window = windows(db)
    labels = {
        "federal": years_label(window["first"], window["last"]),
        "toronto": years_label(window["first_toronto"], window["last_toronto"]),
    }
    organizations = db.rows("contracts_by_organization", window)
    for row in organizations:
        if row["value"] < RULES["min_contract_value"] or row["contracts"] < RULES["min_contracts"]:
            continue
        level, name, period = row["level"], row["organization"], labels[row["level"]]
        if (row["nc_value"] or 0) >= RULES["sole_source"]:
            add(
                "sole_source",
                level,
                name,
                None,
                period,
                row["nc_value"],
                RULES["sole_source"],
                row["value"] * row["nc_value"],
                f"{row['nc_value']:.0%} of contract value was awarded without competition ({row['nc_count']:.0%} of contracts by number).",
            )
        if (row["top3_share"] or 0) >= RULES["top3"]:
            add(
                "vendor_concentration",
                level,
                name,
                row["top_vendor"],
                period,
                row["top3_share"],
                RULES["top3"],
                row["value"] * row["top3_share"],
                f"Three of {row['vendor_count']:,} vendors hold {row['top3_share']:.0%} of contract value. The largest is {row['top_vendor']}.",
            )
    if "federal" in db.contract_years:
        for row in db.rows(
            "contracts_growth",
            {"min_original": MIN_ORIGINAL, "min_increase": RULES["min_growth_dollars"], "row_limit": 5000},
        ):
            if row["growth"] >= RULES["growth"]:
                add(
                    "contract_growth",
                    "federal",
                    row["organization"] or "Not stated",
                    row["vendor"],
                    f"Signed {row['contract_date'].year}",
                    row["growth"],
                    RULES["growth"],
                    row["increase"],
                    f"The contract went from {dollars(row['original_value'])} at award to {dollars(row['value'])}"
                    + (
                        f" ({row['description']})."
                        if row["description"] and len(row["description"]) < 80
                        else "."
                    ),
                )
        if db.has("raw.federal_contracts"):
            for row in db.rows("flags_consulting", {"first": window["first"], "last": window["last"]}):
                part = (row["consulting"] or 0) / row["total_value"] if row["total_value"] else 0
                if (
                    row["total_value"]
                    and row["total_value"] >= RULES["min_contract_value"]
                    and part >= RULES["consulting"]
                ):
                    add(
                        "consultant_reliance",
                        "federal",
                        row["organization"],
                        None,
                        labels["federal"],
                        part,
                        RULES["consulting"],
                        row["consulting"],
                        f"Management and information technology consultants make up {part:.0%} of contract value.",
                    )
    year_federal, year_city = window["last"], window["last_toronto"]
    for row in db.rows(
        "flags_year_end",
        {
            "year_federal": year_federal,
            "year_toronto": year_city,
            "min_records": RULES["min_records"],
            "min_card_value": RULES["min_card_value"],
        },
    ):
        if (row["share"] or 0) < RULES["year_end"]:
            continue
        month = "December" if row["level"] == "toronto" else "March"
        year = year_label(year_city if row["level"] == "toronto" else year_federal)
        what = "purchasing-card spending" if row["kind"] == "cards" else "contracts signed in the year"
        add(
            "year_end_spike",
            row["level"],
            row["organization"],
            "Purchasing cards" if row["kind"] == "cards" else "Contracts",
            year,
            row["share"],
            RULES["year_end"],
            row["month_value"],
            f"{month} held {row['share']:.0%} of the {what}. An even spread would be 8%.",
        )
    return organizations


def sole_source_chart(db, organizations):
    rows = [
        row
        for row in organizations
        if row["value"] >= RULES["min_contract_value"]
        and row["contracts"] >= RULES["min_contracts"]
        and row["nc_value"] is not None
    ]
    rows = sorted(rows, key=lambda row: (-row["nc_value"], row["organization"]))[:15]
    if not rows:
        return None
    window = windows(db)
    return ranked(
        [
            bar(
                row["organization"],
                share(row["nc_value"]),
                row["level"],
                f"{dollars(row['value'])} in contracts",
            )
            for row in rows
        ],
        "percent",
        f"Federal {years_label(window['first'], window['last'])}; Toronto {years_label(window['first_toronto'], window['last_toronto'])}",
        [
            ref
            for level in db.contract_years
            for ref in refs(
                db,
                level,
                "Organizations with at least $50 million in contracts and 50 "
                "contracts. Advance contract award notices count as non-competitive.",
            )[:1]
        ],
    )


def monthly_value(db):
    if not db.has("core.contracts"):
        return None
    lines = []
    found = db.rows("monthly_contract_value")
    for level in ("federal", "toronto"):
        if level in db.contract_years:
            through = db.contract_years[level]["through"]
            lines.append(
                (
                    level,
                    LEVEL_LABEL[level],
                    level,
                    {
                        row["month"]: row["value"]
                        for row in found
                        if row["level"] == level and row["month"] <= through
                    },
                )
            )
    return time_series(
        lines,
        "month",
        "cad",
        [
            ref
            for level in db.contract_years
            for ref in refs(
                db,
                level,
                "One very large contract can make a month spike: March 2025 holds three shipbuilding contracts worth about $18 billion. The "
                "table below also counts contracts, which is steadier."
                if level == "federal"
                else None,
            )[:1]
        ],
    )


def month_profile(db):
    if not db.has("core.contracts"):
        return None
    window = windows(db)
    rows = [{**row, "month_name": MONTHS[row["month"] - 1]} for row in db.rows("month_profile", window)]
    keys = [
        "federal_contract_count",
        "federal_contract_value",
        "toronto_contract_count",
        "toronto_contract_value",
        "toronto_card_value",
    ]
    rows = [
        {"month": row["month"], "month_name": row["month_name"], **{key: share(row[key]) for key in keys}}
        for row in rows
    ]
    sources = [
        ref
        for level in db.contract_years
        for ref in refs(
            db,
            level,
            f"Complete years only: {years_label(window['first'], window['last'])}."
            if level == "federal"
            else f"Complete years only: {years_label(window['first_toronto'], window['last_toronto'])}.",
        )[:1]
    ]
    if any(row["toronto_card_value"] is not None for row in rows):
        sources.append(source_ref("toronto.pcards"))
    return table(rows, sources)


# --- Results -------------------------------------------------------------------


def target_flags(db, add, sources):
    if not db.has("raw.infobase_results"):
        return
    found = db.rows("flags_targets")
    for row in found:
        if (
            row["assessed"] >= RULES["min_targets"]
            and row["missed"] / row["assessed"] >= RULES["missed_targets"]
        ):
            part = row["missed"] / row["assessed"]
            add(
                "missed_target",
                "federal",
                row["organization"],
                None,
                row["fiscal_year"],
                part,
                RULES["missed_targets"],
                None,
                f"{row['missed']} of {row['assessed']} published results targets with an outcome were not met.",
            )
    if found:
        year = int(found[0]["fiscal_year"][:4])
        ref = {
            **source_ref(
                "federal.infobase_program",
                date(year + 1, 3, 31),
                "Departments set their own targets, and some are easier than others. Targets with "
                "no result yet are left out.",
            ),
            "name": "GC InfoBase, results indicators",
        }
        sources.setdefault(ref["name"], ref)


def late_project_flags(db, add, sources):
    if not db.has("core.infrastructure_projects"):
        return
    for row in db.rows("flags_late_projects", {"months": RULES["months_late"]}):
        where = f" ({row['municipality']})" if row["municipality"] else ""
        add(
            "capital_delay",
            "ontario",
            row["organization"] or "Not stated",
            f"{row['title']}{where}",
            f"At {row['published']:%Y-%m-%d}",
            row["months_late"],
            RULES["months_late"],
            row["total_cost"],
            f"The target date was {row['end_date']:%B} {row['end_date'].year}. The list still showed it as {(row['status'] or 'not complete').lower()} "
            f"{row['months_late']} months later.",
            unit="count",
        )
        remember(sources, "ontario.ontario_builds", row["published"])


NOTES = [
    note(
        "What a flag is",
        "A fixed rule applied to published figures. It is a prompt for a closer look, not proof of waste or wrongdoing. We have not asked "
        "the organizations for their side.",
    ),
    note(
        "Who gets tested",
        "Contract rules look at organizations with at least $50 million and 50 contracts over the five newest complete years. Budget rules "
        "look at programs of $50 million or more. Smaller ones are not flagged, which does not mean they are fine.",
    ),
    note(
        "The thresholds are ours",
        "Each flag shows the level that sets it off. We chose these levels; they are not official standards.",
    ),
    note(
        "More data means more flags",
        "The federal government publishes far more detail than Ontario or Toronto, so it has more flags. Ontario has no contract "
        "list, and Toronto publishes no data that sets its divisions' budgets beside what they spent, except for police.",
    ),
    note(
        "Not checked yet",
        "Auditors' findings are not covered because they are published as reports, not data. Late projects are checked for Ontario only.",
    ),
]
