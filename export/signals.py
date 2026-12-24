"""Every "worth a closer look" signal, defined once: what it measures, when it is raised,
the ordinary reason for it, and the query that finds it.

A signal is a rule applied to published figures, not a verdict. To add one, add an entry to
SIGNALS and a query. The thresholds are config.FLAG_RULES, the same numbers the flags page uses.

A query returns one row per initiative and year (and per case, such as one contract), with
the columns level, organization_id, program, year_start (when it occurred), award_year_start,
metric, amount, base_amount, count, base_count, case_name, case_detail and, optionally,
case_id and overall_metric (the metric over every year tested).
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from export.config import FLAG_RULES as RULES
from export.config import GOVERNMENTS, METHOD_FROM, MIN_ORIGINAL
from export.pages.contracts import windows
from export.pages.flags import dollars, percent


@dataclass(frozen=True)
class Run:
    """One query for one source. ``params`` may depend on the database, such as the newest year."""

    query: str
    needs: str  # the table without which there is nothing to test
    source: str  # key of export/sources.py
    params: Mapping[str, Any] = field(default_factory=dict)
    window: Callable[..., dict] | None = None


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


def contract_window(level):
    suffix = "" if level == "federal" else f"_{level}"

    def window(db):
        found = windows(db)
        return {"level": level, "first": found[f"first{suffix}"], "last": found[f"last{suffix}"]}

    return window


def rules(*names):
    return {name: RULES[name] for name in names}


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
        runs=(
            *(
                Run(
                    "signal_over_plan",
                    "core.spending",
                    GOVERNMENTS[level].program_source,
                    {"source": GOVERNMENTS[level].program_source, **rules("min_budget", "over")},
                )
                for level in ("federal", "ontario")
            ),
            Run(
                "signal_over_plan_police",
                "raw.toronto_police_by_command",
                "toronto.police_budget",
                {"source": "toronto.police_budget", **rules("min_budget", "over")},
            ),
        ),
    ),
    Signal(
        id="unspent",
        label="Approved money not spent",
        measure="The part of the money approved by the end of the year that was not spent.",
        rule=f"Raised when an organization left at least {percent(RULES['lapsed_department'])} of "
        f"{dollars(RULES['min_authority'])} or more unspent.",
        ordinary_reason="Projects slip for reasons such as weather or negotiations, and savings also show up this way.",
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
    ),
    Signal(
        id="no_competition",
        label="Awarded without competition",
        measure="Share of contracts awarded without competition, by value and by number.",
        rule=f"Raised when at least {percent(RULES['sole_source'])} of an organization's contract value had no competition. {TESTED}",
        ordinary_reason="Emergencies, patents and security needs can leave only one possible supplier.",
        metric_label="Share of contract value",
        metric_unit="percent",
        amount_label="Awarded without competition",
        runs=tuple(
            Run(
                "signal_no_competition",
                "core.contracts",
                source,
                {**SIZE, **rules("sole_source")},
                contract_window(level),
            )
            for level, source in (
                ("federal", "federal.contracts"),
                ("toronto", "toronto.non_competitive_contracts"),
            )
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
        runs=(
            Run(
                "signal_single_bid",
                "core.contracts",
                "federal.contracts",
                {**SIZE, **rules("sole_source")},
                contract_window("federal"),
            ),
        ),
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
    ),
)


def signal_rows(db, signal):
    """Every row a signal's queries find."""
    rows = []
    for run in signal.runs:
        if db.has(run.needs):
            rows += db.rows(run.query, {**run.params, **(run.window(db) if run.window else {})})
    return rows
