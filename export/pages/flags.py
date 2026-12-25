"""flags.json, the "Worth a closer look" page: every initiative with a signal, and how records
spread over the year.

The signals themselves are defined in export/signals.py. This page adds nothing to them.
"""

import calendar
from datetime import date

from export import headlines as say
from export.common import (
    answer,
    cited,
    dollars,
    note,
    share,
    table,
    titled,
    windows,
    year_label,
    years_label,
)
from export.config import GOVERNMENTS, PANDEMIC_YEARS, PERIOD_NOTES, WINDOW
from export.config import SIGNAL_RULES as RULES
from export.pages.contracts import refs
from export.signals import SIGNALS, initiatives

MONTHS = list(calendar.month_name)[1:]


def flags(db):
    found = db.once(initiatives)
    profile = month_profile(db)
    marked = marked_years()
    signals = [block for signal in SIGNALS if (block := signal_entry(db, signal, found or [], marked))]
    return {
        **answer(None, say.closer_look(found, signals)),  # counts programs, not dollars
        "signals": signals or None,
        "initiatives": found or None,
        "marked_years": marked,
        "year_end": year_end(db, profile),
        "month_profile": profile,
        "notes": [*NOTES, *not_raised(db, signals)],
    }


def not_raised(db, signals):
    """The rules that were applied and matched nothing, so that they are not taken for untested."""
    raised = {block["id"] for block in signals}
    clear = [
        signal.label
        for signal in SIGNALS
        if signal.id not in raised and any(run.applies(db) for run in signal.runs)
    ]
    return [note("Tested, and matched by nothing", f"{'; '.join(clear)}.")] if clear else []


def marked_years():
    """The pandemic years, as each government labels its fiscal years."""
    label, starts = PANDEMIC_YEARS
    months = {government.first_month for government in GOVERNMENTS.values()}
    return {
        "label": label,
        "years": sorted({year_label(date(year, month, 1)) for year in starts for month in months}),
    }


def years_explained(db, signal, raised):
    """What was particular about years that raised a signal (config.PERIOD_NOTES of its sources), each with those years."""
    years = {
        year["fiscal_year"]
        for row in raised
        for block in row["signals"]
        if block["signal"] == signal.id
        for year in block["years"]
    }
    notes = []
    for source in dict.fromkeys(run.source for run in signal.runs if run.applies(db)):
        for found in PERIOD_NOTES.get(source, ()):
            about = {
                year_label(date(year, found.first.month, 1))
                for year in range(found.first.year, found.last.year + 1)
            }
            if about & years:
                notes.append(
                    {
                        "years": sorted(about & years),
                        "title": found.label,
                        "text": db.fill(found.text),
                        **cited(found.source),
                    }
                )
    return notes


def signal_entry(db, signal, found, marked):
    """One signal as the site shows it, or None when nothing raised it."""
    raised = [row for row in found if any(block["signal"] == signal.id for block in row["signals"])]
    if not raised:
        return None
    return {
        "id": signal.id,
        "headline": say.signal(signal, raised, marked),
        "label": signal.label,
        "measure": signal.measure,
        "rule": signal.rule,
        "ordinary_reason": signal.ordinary_reason,
        **({"reason_source": cited(signal.reason_source)["source"]} if signal.reason_source else {}),
        **({"period_notes": notes} if (notes := years_explained(db, signal, raised)) else {}),
        "metric_label": signal.metric_label,
        "metric_unit": signal.metric_unit,
        "metric_over": signal.metric_over,
        "amount_label": signal.amount_label,
        "other_reading": signal.other_reading,
        "order": signal.order,
        "section": dict(zip(("path", "title"), signal.section, strict=True)) if signal.section else None,
        "initiatives": len(raised),
        "sources": [
            db.ref(source) for source in dict.fromkeys(run.source for run in signal.runs if run.applies(db))
        ],
    }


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
        sources.append(db.ref("toronto.pcards"))
    return table(rows, sources)


NOTES = [
    note(
        "What a signal is",
        "A fixed rule applied to published figures. It is a prompt for a closer look, not proof of waste or wrongdoing. We have not asked "
        "the organizations for their side.",
    ),
    note(
        "Amounts are not money lost",
        "An amount is the size of what is worth asking about. Several signals can be about the same dollars, so they are never added together.",
    ),
    note(
        "Each amount is in the year it happened",
        "A contract also shows the year it was awarded, which may have been under another government.",
    ),
    note(
        "Who gets tested",
        f"Contract rules look at organizations with at least {dollars(RULES['min_contract_value'])} in contracts over the newest {WINDOW} "
        f"complete years. Plan rules look at programs of {dollars(RULES['min_budget'])} or more. Smaller ones are not tested, which does not "
        "mean they are fine.",
    ),
    note(
        "The thresholds are ours",
        "Each signal states the level that raises it. We chose these levels; they are not official standards.",
    ),
    note(
        "More data means more signals",
        "The federal government publishes far more detail than Ontario or Toronto, so it has more signals. Ontario has no contract "
        "list, and Toronto publishes no data that sets its divisions' budgets beside what they spent, except for police.",
    ),
    note(
        "Not checked yet",
        "Auditors' findings are not covered because they are published as reports, not data. Late projects are checked for Ontario only.",
    ),
]
