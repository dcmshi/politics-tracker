"""flags.json: patterns worth a closer look.

A flag is a rule applied to published figures. It is a prompt to ask questions, not proof
of waste. Every threshold is in config.FLAG_RULES and is shown on the site in words (KINDS).
"""

import calendar
from datetime import date

from export import headlines as say
from export.common import cad, note, share, source_ref, table, titled, year_label, years_label
from export.config import FLAG_RULES as RULES
from export.config import GOVERNMENTS, MIN_ORIGINAL
from export.pages import spending as sp
from export.pages.contracts import refs, windows
from export.sources import SOURCES

MONTHS = list(calendar.month_name)[1:]
PROMPT = "A flag is a prompt for a closer look, not proof of waste."


def dollars(amount):
    size, word = (1e9, "billion") if abs(amount) >= 999.5e6 else (1e6, "million")
    return f"${amount / size:,.1f}".removesuffix(".0") + f" {word}"


def percent(fraction):
    return f"{fraction:.0%}"


TESTED = (
    f"Tested: organizations with at least {dollars(RULES['min_contract_value'])} and "
    f"{RULES['min_contracts']} contracts."
)


# What raises each flag, in words, in the order the site shows them. A kind is added here
# and in web/src/lib/components/flags.ts (its name, meaning and ordinary explanation).
KINDS = {
    "lapsed_budget": f"Raised when a program of {dollars(RULES['min_budget'])} or more spent at least {percent(RULES['under'])} "
    f"less than planned, or a department left at least {percent(RULES['lapsed_department'])} of "
    f"{dollars(RULES['min_authority'])} or more unspent.",
    "overspent_budget": f"Raised when a program of {dollars(RULES['min_budget'])} or more spent at least "
    f"{percent(RULES['over'])} more than planned.",
    "sole_source": f"Raised when at least {percent(RULES['sole_source'])} of an organization's contract value had no competition. {TESTED}",
    "vendor_concentration": f"Raised when three vendors hold at least {percent(RULES['top3'])} of an organization's contract value. {TESTED}",
    "consultant_reliance": f"Raised when management and IT consultants are at least {percent(RULES['consulting'])} of an "
    "organization's contract value. "
    f"Tested: federal organizations with at least {dollars(RULES['min_contract_value'])} in contracts.",
    "contract_growth": f"Raised when a contract's value rose by at least {percent(RULES['growth'])} and "
    f"{dollars(RULES['min_growth_dollars'])} after award.",
    "year_end_spike": f"Raised when the last month of the fiscal year holds at least {percent(RULES['year_end'])} of the year's "
    f"records; an even month holds 8%. Tested: organizations with at least {RULES['min_records']} contracts in the year.",
    "missed_target": f"Raised when at least {percent(RULES['missed_targets'])} of a department's results targets were not met. "
    f"Tested: departments with at least {RULES['min_targets']} targets that have an outcome.",
    "capital_delay": f"Raised when a project was not marked complete {RULES['months_late']} months or more after its target date.",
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
    if db.has("core.contracts"):
        contract_flags(db, add)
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
    groups = [
        {"kind": kind, "rule": rule, "records": sum(row["kind"] == kind for row in rows)}
        for kind, rule in KINDS.items()
    ]
    groups = [group for group in groups if group["records"]]
    profile = month_profile(db)
    return {
        "answer": f"{len(rows):,} records match one of {len(groups)} fixed rules. Each is worth a closer look; none is proof of waste."
        if rows
        else None,
        "groups": groups or None,
        "year_end": year_end(db, profile),
        "flags": table(rows[:2000], references, len(rows)),
        "month_profile": profile,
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
        picked = sp.pick_source(db, level, GOVERNMENTS[level].program_source, need_actual=True)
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
    picked = sp.pick_source(db, "federal", GOVERNMENTS["federal"].organization_source, need_actual=True)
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
    if source in SOURCES:
        ref = source_ref(source, as_of)
        sources.setdefault(ref["name"], ref)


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


# One panel per kind of record: (MonthProfileRow field, label, level). Purchasing cards are
# published as monthly totals, so they can only be shown by value.
YEAR_END_PANELS = [
    ("federal_contract_count", "federal contracts", "federal"),
    ("toronto_contract_count", "Toronto contracts", "toronto"),
    ("toronto_card_value", "Toronto purchasing-card spending", "toronto"),
]


def year_end(db, profile):
    """The calendar profile, rearranged into fiscal years so the year-end month is last."""
    if not profile:
        return None
    window = windows(db)
    periods = {
        "federal": years_label(window["first"], window["last"]),
        "toronto": years_label(window["first_toronto"], window["last_toronto"]),
    }
    panels = []
    for key, label, level in YEAR_END_PANELS:
        shares = {row["month"]: row for row in profile["rows"] if row[key] is not None}
        if not shares:
            continue
        first = GOVERNMENTS[level].first_month
        panels.append(
            {
                "label": label,
                "level": level,
                "measure": "value" if key.endswith("_value") else "count",
                "period_label": periods[level],
                "months": [
                    {"month_name": MONTHS[month - 1], "share": shares[month][key] if month in shares else 0}
                    for month in [*range(first, 13), *range(1, first)]
                ],
            }
        )
    block = {
        "headline": None,
        "even_share": round(1 / 12, 4),
        "panels": panels,
        "sources": profile["sources"],
    }
    return titled(block, say.year_end(block)) if panels else None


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
