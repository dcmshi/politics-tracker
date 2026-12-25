"""explore/<level>/payees/<organization id>.json: who an organization paid, program by program.

A second way down from an organization, beside its spending: the Public Accounts name every payee
above a limit, under the Public Accounts' own programs. The amounts are cash paid in the year, on
their own basis, so nothing here is a part of the spending steps.
"""

from collections import defaultdict
from itertools import groupby

from export import headlines as say
from export.common import breaks, breaks_of, cad, real_change, share, time_series, year_after, year_label
from export.config import INCOMPLETE_BEFORE, NAME_KINDS

PAYEES_SHOWN = 10  # per program and year; the rest are one amount


class PayeeLists:
    """One kind of payment (an explore.Records with ``by``) for every organization of a level."""

    def __init__(self, db, level, kind):
        self.db, self.level, self.kind = db, level, kind
        self.years = defaultdict(dict)  # {organization: {year: its rows, largest program first}}
        self.program_names = defaultdict(dict)  # {organization: {program id: newest name}}
        db.setup("named")
        rows = db.rows("explore_payees", {"source": kind.source, "shown": PAYEES_SHOWN})
        for (organization_id, start), group in groupby(
            rows, key=lambda row: (row["organization_id"], row["year_start"])
        ):
            group = list(group)
            self.years[organization_id][start] = group
            for row in group:
                self.program_names[organization_id][row["program_id"]] = row["program"]

    def total(self, organization_id, start):
        return sum(row["amount"] for row in self.years[organization_id][start])

    def summary(self, organization_id, start):
        """The year's entry in ``records``: how much and to how many. The list itself is in the payee file."""
        rows = self.years.get(organization_id, {}).get(start)
        if not rows:
            return None
        return {
            "kind": self.kind.key,
            "total_count": rows[0]["year_payees"],
            "total_amount": cad(self.total(organization_id, start)),
            "rows": [],
        }

    def block(self, organization_id, name, place_of):
        """Every year of one organization. ``place_of`` gives a payee's place in the file's list of names."""
        years = self.years.get(organization_id)
        if not years:
            return None
        kind, source = self.kind, self.kind.source
        totals = {start: self.total(organization_id, start) for start in years}
        programs = {key: place for place, key in enumerate(sorted(self.program_names[organization_id]))}
        trend = time_series(
            [(kind.key, kind.label, self.level, totals)],
            "year",
            "cad",
            [self.db.ref(source)],
            events=breaks(source),
            incomplete_before=INCOMPLETE_BEFORE.get(source),
        )
        trend["headline"] = say.year_on_year(
            trend, kind.key, f"{name} paid {{value}} in {kind.noun} in {{period}}"
        )
        return {
            "key": kind.key,
            "trend": trend,
            "programs": [
                {"id": key, "name": self.program_names[organization_id][key]} for key in sorted(programs)
            ],
            "years": [
                {
                    "fiscal_year": year_label(start),
                    "amount": cad(totals[start]),
                    **self.change(totals, start),
                    "payee_count": rows[0]["year_payees"],
                    "unnamed": cad(sum(row["unnamed"] or 0 for row in rows)),
                    "headline": say.largest_part(
                        [
                            {"name": row["program"], "share": share(row["amount"], totals[start])}
                            for row in rows
                        ],
                        kind.parts,
                        f"{kind.noun} by {name}",
                        year_label(start),
                    )
                    if totals[start] > 0
                    else None,
                    "programs": [
                        {
                            "program": programs[row["program_id"]],
                            "amount": cad(row["amount"]),
                            "unnamed": cad(row["unnamed"]),
                            **(
                                {
                                    "not_named": [
                                        [kind, cad(float(amount))] for kind, amount in row["not_named"]
                                    ]
                                }
                                if row["not_named"]
                                else {}
                            ),
                            "payee_count": row["payee_count"],
                            "payees": [
                                [place_of(payee), cad(float(amount))] for payee, amount in row["payees"]
                            ],
                        }
                        for row in rows
                    ],
                }
                for start, rows in sorted(years.items())
            ],
        }

    def change(self, totals, start):
        before = totals.get(year_after(start, -1))
        if start == min(totals):
            status = "first_year"
        elif start in [found.day for found in breaks_of(self.kind.source)]:
            status = "not_comparable"
        else:
            status = "ok" if before else "new"
        value = real_change(self.db, self.level, totals[start], before, start) if status == "ok" else None
        return {
            "change_real": value,
            "change_status": "not_comparable" if status == "ok" and value is None else status,
        }


def payee_page(level, organization_id, name, lists):
    """The file of one organization, or None when no source names anybody it paid."""
    names = {}

    def place_of(payee):
        return names.setdefault(payee, len(names))

    kinds = [found for kind in lists if (found := kind.block(organization_id, name, place_of))]
    if not kinds:
        return None
    reasons = {
        kind
        for block in kinds
        for year in block["years"]
        for program in year["programs"]
        for kind, _ in program.get("not_named", ())
    }
    return {
        "level": level,
        "id": organization_id,
        "name": name,
        "payees": list(names),
        **(
            {"not_named_labels": {key: kind.plural for key, kind in NAME_KINDS.items() if key in reasons}}
            if reasons
            else {}
        ),
        "kinds": kinds,
    }
