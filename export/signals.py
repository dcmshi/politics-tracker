"""Every "worth a closer look" signal, defined once: what it measures, when it is raised,
the ordinary reason for it, and the query that finds it.

A signal is a rule applied to published figures, not a verdict. To add one, add an entry to
SIGNALS and a query; the thresholds are config.SIGNAL_RULES. The closer-look page and the
explorer both show what initiatives() returns.

A query returns one row per initiative and year (and per case, such as one contract), with
the columns level, organization_id (organization_key of setup_organization_of.sql), program,
year_start (when it occurred), award_year_start, metric, amount, base_amount, count, base_count,
case_name, case_detail and, optionally, case_id (which joins one case's years) and
overall_metric (the metric over every year tested), other_metric and other_amount (the same figures
by the other reading of the rule that Signal.other_reading names).
"""

from collections import defaultdict
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from itertools import groupby
from typing import Any

from export.common import cad, dollars, percent, share, slug, windows, year_label
from export.config import GOVERNMENTS, METHOD_FROM, MIN_ORIGINAL, TRANSIT
from export.config import SIGNAL_RULES as RULES

CASES_SHOWN = 100  # per initiative and signal, largest first


@dataclass(frozen=True)
class Run:
    """One query for one source. ``params`` may depend on the database, such as the newest year."""

    query: str
    needs: str  # the table without which there is nothing to test
    source: str  # key of export/sources.py
    params: Mapping[str, Any] = field(default_factory=dict)
    window: Callable[..., dict] | None = None

    def applies(self, db):
        """Whether there is anything to test: a budget with no actual spending beside it is not."""
        return db.has(self.needs) and (self.needs != "core.spending" or db.newest(self.source) is not None)


@dataclass(frozen=True)
class Signal:
    id: str
    label: str
    measure: str
    rule: str
    ordinary_reason: str
    metric_label: str
    metric_unit: str  # percent | count
    amount_label: str | None
    runs: tuple[Run, ...]
    # What one metric belongs to: a year of the initiative, or one case such as a contract.
    metric_of: str = "year"
    # What the site lists first: the largest amount, or what recurred in the most years.
    order: str = "amount"
    # An initiative's own metric: its highest year or case, or the figure over all years tested.
    metric_over: str = "highest"
    # A second way to read the rule, shown beside the metric: what the other figure includes.
    other_reading: str | None = None


def contract_window(level):
    suffix = "" if level == "federal" else f"_{level}"

    def window(db):
        found = windows(db)
        return {"level": level, "first": found[f"first{suffix}"], "last": found[f"last{suffix}"]}

    return window


def rules(*names):
    return {name: RULES[name] for name in names}


def last_month(level):
    """The month a fiscal year ends in."""
    return (GOVERNMENTS[level].first_month - 2) % 12 + 1


def plan_runs(sign, threshold):
    """Programs against their plan, wherever a government publishes both."""
    params = {"sign": sign, "threshold": threshold, **rules("min_budget")}
    police = "toronto.police_budget"
    return (
        *(
            Run("signal_plan_gap", "core.spending", source, {"source": source, **params})
            for source in dict.fromkeys(government.program_source for government in GOVERNMENTS.values())
        ),
        Run("signal_plan_gap_police", "raw.toronto_police_by_command", police, {"source": police, **params}),
    )


def contract_runs(query, params, sources, needs="core.contracts"):
    """One run per government that publishes the contracts a rule needs."""
    return tuple(
        Run(query, needs, source, params(level) if callable(params) else params, contract_window(level))
        for level, source in sources.items()
    )


# The name a government's transit goes by in its budget, which is how the explorer knows it.
TRANSIT_NAMES = {"toronto": "Toronto Transit Commission - Conventional"}


def transit_runs(query, *names, prices=False):
    """One run for each government whose own transit files its costs, fares and trips."""
    source = "transport.municipal_transit"
    return tuple(
        Run(
            query,
            "raw.ontario_municipal_transit",
            source,
            {
                "level": level,
                "organization": TRANSIT_NAMES[level],
                "municipality_id": municipality,
                **({"price_place": GOVERNMENTS[level].price_place} if prices else {}),
                **rules(*names),
            },
        )
        for level, municipality in TRANSIT.items()
    )


FEDERAL_CONTRACTS = {"federal": "federal.contracts"}
CONTRACTS = {**FEDERAL_CONTRACTS, "toronto": "toronto.awarded_contracts"}
SIZE = rules("min_contract_value", "min_contracts")
TESTED = (
    f"Tested: organizations with at least {dollars(RULES['min_contract_value'])} and "
    f"{RULES['min_contracts']} such contracts over the newest complete years."
)
SIGNALS = (
    Signal(
        id="over_plan",
        label="Over plan",
        measure="Actual spending above what was planned or approved for the year.",
        rule=f"Raised when a program planned at {dollars(RULES['min_budget'])} or more spent at least "
        f"{percent(RULES['over'])} more than planned.",
        ordinary_reason="Demand-driven programs grow with need, and budgets are often topped up during the year.",
        metric_label="Above plan",
        metric_unit="percent",
        amount_label="Spent above plan",
        runs=plan_runs(1, RULES["over"]),
        order="years",
    ),
    Signal(
        id="under_plan",
        label="Under plan",
        measure="Actual spending below what was planned or approved for the year.",
        rule=f"Raised when a program planned at {dollars(RULES['min_budget'])} or more spent at least "
        f"{percent(RULES['under'])} less than planned.",
        ordinary_reason="Projects slip for reasons such as weather or negotiations, and savings also show up this way.",
        metric_label="Below plan",
        metric_unit="percent",
        amount_label="Planned but not spent",
        runs=plan_runs(-1, RULES["under"]),
        order="years",
    ),
    Signal(
        id="unspent",
        label="Approved money not spent",
        measure="The part of the money approved by the end of the year that was not spent.",
        rule=f"Raised when an organization left at least {percent(RULES['lapsed_department'])} of "
        f"{dollars(RULES['min_authority'])} or more unspent.",
        ordinary_reason="Projects slip for reasons such as weather or negotiations, and savings also show up this way. A revolving fund, "
        "which keeps what it earns, can look underspent every year: its approved amount appears to include money built up earlier.",
        metric_label="Left unspent",
        metric_unit="percent",
        amount_label="Not spent",
        runs=(
            Run(
                "signal_unspent",
                "core.spending",
                "federal.infobase_org",
                {"source": "federal.infobase_org", **rules("min_authority", "lapsed_department")},
            ),
        ),
        order="years",
    ),
    Signal(
        id="contract_growth",
        label="Contract grew after award",
        measure="What a contract is worth now against its value when it was signed.",
        rule=f"Raised when a contract's value rose by at least {percent(RULES['growth'])} and "
        f"{dollars(RULES['min_growth_dollars'])} after award.",
        ordinary_reason="Planned option years and added scope are recorded as amendments.",
        metric_label="Growth of the contract that grew most",
        metric_unit="percent",
        amount_label="Added after award",
        runs=(
            Run(
                "signal_contract_growth",
                "raw.federal_contracts",
                "federal.contracts",
                {"from": METHOD_FROM, "min_original": MIN_ORIGINAL, **rules("growth", "min_growth_dollars")},
            ),
        ),
        metric_of="case",
    ),
    Signal(
        id="no_competition",
        label="Awarded without competition",
        measure="Share of contracts awarded without competition, by value and by number.",
        rule=f"Raised when at least {percent(RULES['sole_source'])} of an organization's contract value had no competition. "
        "Contracts given after an advance notice, where a supplier is named and others may object, are not in that share; the figure with "
        f"them is shown beside it. {TESTED}",
        ordinary_reason="Emergencies, patents and security needs can leave only one possible supplier.",
        metric_label="Share of contract value",
        metric_unit="percent",
        amount_label="Awarded without competition",
        metric_over="all years",
        other_reading="Counting advance notices as no competition",
        runs=contract_runs(
            "signal_no_competition",
            {**SIZE, **rules("sole_source")},
            {**FEDERAL_CONTRACTS, "toronto": "toronto.non_competitive_contracts"},
        ),
    ),
    Signal(
        id="single_bid",
        label="Competitions with one bid",
        measure="Share of competitive contracts that drew only one bid, by value and by number.",
        rule=f"Raised when competitions with one bid were at least {percent(RULES['sole_source'])} of an organization's competitive "
        f"contract value. {TESTED}",
        ordinary_reason="Specialized work has few suppliers, and some firms do not bid when one is well placed.",
        metric_label="Share of competitive contract value",
        metric_unit="percent",
        amount_label="Awarded on one bid",
        metric_over="all years",
        runs=contract_runs("signal_single_bid", {**SIZE, **rules("sole_source")}, FEDERAL_CONTRACTS),
    ),
    Signal(
        id="few_vendors",
        label="Few vendors",
        measure="Share of contract value held by an organization's three largest vendors.",
        rule=f"Raised when three vendors hold at least {percent(RULES['top3'])} of an organization's contract value. {TESTED}",
        ordinary_reason="Some markets, such as transit vehicles, have few suppliers.",
        metric_label="Held by three vendors",
        metric_unit="percent",
        amount_label="Contracts with the three vendors",
        metric_over="all years",
        runs=contract_runs("signal_few_vendors", {**SIZE, **rules("top3")}, CONTRACTS),
    ),
    Signal(
        id="consultants",
        label="Heavy consultant use",
        measure="Share of contract value that goes to management and information technology consultants.",
        rule=f"Raised when these consultants are at least {percent(RULES['consulting'])} of an organization's contract value. "
        f"Tested: organizations with at least {dollars(RULES['min_contract_value'])} in contracts over the newest complete years.",
        ordinary_reason="Short-term specialist work can cost less than hiring.",
        metric_label="Share of contract value",
        metric_unit="percent",
        amount_label="Contracts with consultants",
        metric_over="all years",
        runs=contract_runs(
            "signal_consultants",
            rules("min_contract_value", "consulting"),
            FEDERAL_CONTRACTS,
            "raw.federal_contracts",
        ),
    ),
    Signal(
        id="year_end_contracts",
        label="Year-end contracts",
        measure="Share of a year's contracts signed in the last month of the fiscal year, by number.",
        rule=f"Raised when the last month holds at least {percent(RULES['year_end'])} of the year's contracts; an even month "
        f"holds {percent(1 / 12)}. Tested: organizations with at least {RULES['min_records']} contracts in the year.",
        ordinary_reason="Annual renewals and grant payments are often scheduled for year-end.",
        metric_label="Signed in the last month",
        metric_unit="percent",
        amount_label="Value of those contracts",
        runs=contract_runs(
            "signal_year_end_contracts",
            lambda level: {"last_month": last_month(level), **rules("min_records", "year_end")},
            CONTRACTS,
        ),
        order="years",
    ),
    Signal(
        id="year_end_cards",
        label="Year-end card purchases",
        measure="Share of a year's purchasing-card spending in the last month of the fiscal year, by value.",
        rule=f"Raised when the last month holds at least {percent(RULES['year_end'])} of the year's card spending; an even month "
        f"holds {percent(1 / 12)}. Tested: divisions that put at least ${RULES['min_card_value']:,.0f} on cards in the year.",
        ordinary_reason="Annual renewals and grant payments are often scheduled for year-end.",
        metric_label="Spent in the last month",
        metric_unit="percent",
        amount_label="Card spending in that month",
        runs=contract_runs(
            "signal_year_end_cards",
            lambda level: {
                "last_month": last_month(level),
                "source": "toronto.pcards",
                **rules("min_card_value", "year_end"),
            },
            {"toronto": "toronto.pcards"},
        ),
        order="years",
    ),
    Signal(
        id="missed_targets",
        label="Results targets missed",
        measure="Share of an organization's own published results targets that were not met.",
        rule=f"Raised when at least {percent(RULES['missed_targets'])} of an organization's results targets were not met. "
        f"Tested: organizations with at least {RULES['min_targets']} targets that have an outcome.",
        ordinary_reason="Targets can be ambitious, or outside the program's control.",
        metric_label="Targets not met",
        metric_unit="percent",
        amount_label=None,
        runs=(
            Run(
                "signal_missed_targets",
                "raw.infobase_results",
                "federal.infobase_program",
                rules("min_targets", "missed_targets"),
            ),
        ),
        order="years",
    ),
    Signal(
        id="late_projects",
        label="Project past its target date",
        measure="Projects not marked complete long after their published target date.",
        rule=f"Raised when a project was not marked complete {RULES['months_late']} months or more after its target date.",
        ordinary_reason="The date or status may not have been updated, and dates move for weather, permits or added work.",
        metric_label="Months late, for the latest project",
        metric_unit="count",
        amount_label="Total cost of the projects",
        runs=(
            Run(
                "signal_late_projects",
                "core.infrastructure_projects",
                "ontario.ontario_builds",
                {"source": "ontario.ontario_builds", **rules("months_late")},
            ),
        ),
        metric_of="case",
    ),
    Signal(
        id="transit_cost_per_trip",
        label="Transit trips cost far more than before",
        measure="What each transit trip costs beyond what riders pay, after inflation, against "
        f"{RULES['trip_cost_years']} years earlier. Depreciation and interest are left out.",
        rule=f"Raised when that cost rose by at least {percent(RULES['trip_cost_rise'])} in {RULES['trip_cost_years']} years. "
        "Tested: the TTC, the only transit service of the three governments that files its costs, fares and trips each year.",
        ordinary_reason="Most costs, such as drivers and track, stay when fewer people ride, as after the pandemic, and holding fares "
        "down is a policy choice.",
        metric_label="Rise per trip after inflation",
        metric_unit="percent",
        amount_label="Cost not covered by fares",
        runs=transit_runs("signal_transit_cost", "trip_cost_years", "trip_cost_rise", prices=True),
        order="years",
    ),
    Signal(
        id="low_fare_share",
        label="Fares cover little of transit’s cost",
        measure="The part of a transit service's running cost that fares do not cover. Depreciation and interest are left out.",
        rule=f"Raised when fares covered less than {percent(RULES['fare_share'])} of the running cost of the year. Tested: the TTC, the only "
        "transit service of the three governments that files its costs and fares each year.",
        ordinary_reason="How much riders pay is a policy choice, and service that keeps running when fewer people ride lowers the share.",
        metric_label="Not covered by fares",
        metric_unit="percent",
        amount_label="Cost not covered by fares",
        runs=transit_runs("signal_fare_share", "fare_share"),
        order="years",
    ),
)


def signal_rows(db, signal):
    """Every row a signal's queries find."""
    rows = []
    for run in signal.runs:
        if run.applies(db):
            rows += db.rows(run.query, {**run.params, **(run.window(db) if run.window else {})})
    return rows


def initiatives(db):
    """Every organization or program with a signal, and all its signals; largest amount first.

    Use db.once(initiatives): several pages show parts of it. None without the organization
    list (made by ingest/accountability.py), since names could not be joined across sources.
    """
    if not db.has("core.organization_names"):
        return None
    db.setup(
        "spending_by_year",
        "suspect_awards",
        "vendor_key",
        "contracts",
        "explore",
        "organization_of",
        "approved_money",
    )
    names = {
        (level, row["organization_id"]): row["name"]
        for level in GOVERNMENTS
        for row in db.rows("explore_organizations", {"level": level})
    }
    sectors = {
        (row["level"], row["organization_id"], row["program"]): row["sector"]
        for row in db.rows(
            "signal_sectors",
            {
                "organization_sources": [found.organization_source for found in GOVERNMENTS.values()],
                "program_sources": [found.program_source for found in GOVERNMENTS.values()],
            },
        )
    }
    found = {}
    for signal in SIGNALS:
        rows = signal_rows(db, signal)
        rows.sort(key=lambda row: (row["level"], row["organization_id"], row["program"] or ""))
        for (level, key, program), group in groupby(
            rows, key=lambda row: (row["level"], row["organization_id"], row["program"])
        ):
            known = (level, key) in names
            path = "/".join([level, key if known else slug(key), *([slug(program)] if program else [])])
            sector = sectors.get((level, key, program)) or sectors.get((level, key, None))
            initiative = found.setdefault(
                path,
                {
                    "id": path,
                    "level": level,
                    "organization_id": key if known else None,
                    "organization": names.get((level, key), key),
                    "program": program,
                    "program_id": slug(program) if program else None,
                    "sector": db.sectors.get(sector),
                    "signals": [],
                },
            )
            initiative["signals"].append(signal_block(signal, list(group)))
    return sorted(found.values(), key=lambda row: (-amount_at_stake(row), row["id"]))


def amount_at_stake(initiative):
    """Signals can be about the same dollars, so the largest counts and they are not added up."""
    return max((block["amount"] or 0 for block in initiative["signals"]), default=0)


def signal_block(signal, rows):
    def number(value):
        return share(value) if signal.metric_unit == "percent" else value

    years = defaultdict(list)
    cases = defaultdict(list)
    for row in rows:
        years[row["year_start"]].append(row)
        if row["case_name"]:
            cases[row.get("case_id") or (row["case_name"], row["year_start"], row["case_detail"])].append(row)
    has_amount = any(row["amount"] is not None for row in rows)
    per_case = signal.metric_of == "case"
    ordered = sorted(
        cases.values(),
        key=lambda group: (
            -sum(row["amount"] or 0 for row in group),
            group[0]["case_name"],
            group[0]["year_start"],
            group[0]["case_detail"] or "",
        ),
    )
    case_blocks = [
        {
            "name": group[0]["case_name"],
            "detail": " ".join((group[0]["case_detail"] or "").split())[:200] or None,
            "metric": number(group[0]["metric"]) if per_case else None,
            "amount": cad(sum(row["amount"] for row in group)) if has_amount else None,
            "original_amount": cad(group[0]["base_amount"]) if per_case else None,
            "award_year": year_label(group[0]["award_year_start"]) if group[0]["award_year_start"] else None,
            "years": [
                {"fiscal_year": year_label(row["year_start"]), "amount": cad(row["amount"])}
                for row in sorted(group, key=lambda row: row["year_start"])
            ],
        }
        for group in ordered[:CASES_SHOWN]
    ]
    return {
        "signal": signal.id,
        "metric": number(rows[0].get("overall_metric") or max(row["metric"] for row in rows)),
        "amount": cad(sum(row["amount"] for row in rows)) if has_amount else None,
        "years": [
            {
                "fiscal_year": year_label(start),
                "metric": None if per_case else number(group[0]["metric"]),
                "amount": cad(sum(row["amount"] for row in group)) if has_amount else None,
                "base_amount": cad(group[0]["base_amount"]) if not per_case else None,
                "count": len(group) if per_case else group[0]["count"],
                "base_count": group[0]["base_count"],
            }
            for start, group in sorted(years.items())
        ],
        "other": {"metric": number(rows[0]["other_metric"]), "amount": cad(rows[0]["other_amount"])}
        if signal.other_reading and rows[0]["other_metric"] != rows[0]["overall_metric"]
        else None,
        "cases": case_blocks,
        "cases_total": len(ordered),
    }
