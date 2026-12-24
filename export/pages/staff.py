"""Staff of an organization in the explorer: full-time equivalents, and what each costs."""

from collections import defaultdict
from statistics import median

from export import headlines as say
from export.common import time_series, year_label, year_ranges
from export.config import STAFF_COST_HIGH, STAFF_COST_TYPE, STAFF_FEW


class Staff:
    """Every organization's staff, from one source.

    Only spending on personnel is divided by staff: total spending mixes in money passed on to
    others. Every year is kept, however high or low: what makes a figure extreme is said beside it.
    ``categories`` is {organization: {year: {type of spending: dollars}}}, from ``spending_source``.
    """

    def __init__(self, db, level, source, categories, spending_source):
        self.db, self.level, self.source, self.spending_source = db, level, source, spending_source
        self.fte = defaultdict(lambda: defaultdict(dict))  # {organization: {measure: {year: staff}}}
        self.costs = defaultdict(dict)  # {organization: {year: dollars for each full-time equivalent}}
        self.few = defaultdict(list)  # {organization: years with fewer than STAFF_FEW}
        self.nobody = defaultdict(list)  # {organization: years with personnel spending and no staff}
        for row in db.rows("explore_staff", {"source": source}):
            organization_id, start, staff = row["organization_id"], row["year_start"], row["fte"]
            # Tenths matter only to the smallest organizations.
            self.fte[organization_id][row["measure"]][start] = (
                round(staff, 1) if staff < 100 and staff % 1 else round(staff)
            )
            spent = categories.get(organization_id, {}).get(start, {}).get(STAFF_COST_TYPE)
            if row["measure"] != "actual" or not spent:
                continue
            if staff:
                self.costs[organization_id][start] = spent / staff
                if staff < STAFF_FEW:
                    self.few[organization_id].append(start)
            else:
                self.nobody[organization_id].append(start)
        by_year = defaultdict(list)
        for found in self.costs.values():
            for start, cost in found.items():
                by_year[start].append(cost)
        self.middle = {start: median(found) for start, found in by_year.items()}

    @property
    def years(self):
        """{organization: {year: staff}}, as reported."""
        return {key: measures["actual"] for key, measures in self.fte.items()}

    def block(self, organization_id, name, events=()):
        """{people, cost}, or None for an organization that publishes no staff."""
        measures = self.fte.get(organization_id)
        if not measures or not any(measures["actual"].values()):
            return None
        people = time_series(
            [
                (key, label, self.level, measures.get(key, {}))
                for key, label in (("actual", "Actual"), ("planned", "Planned"))
            ],
            "year",
            "count",
            [self.db.ref(self.source, money=False)],
            events=events,
        )
        people["headline"] = say.staff_trend(people, name)
        cost = time_series(
            [
                (
                    "cost",
                    "Personnel spending per full-time equivalent",
                    self.level,
                    self.costs.get(organization_id, {}),
                )
            ],
            "year",
            "cad",
            [
                self.db.ref(self.source, basis="staff_cost"),
                self.db.ref(self.spending_source, basis="staff_cost"),
            ],
            events=events,
        )
        if cost:
            newest = max(self.costs[organization_id])
            high = newest in self.high_years(organization_id)
            cost["headline"] = say.staff_cost(cost, name, self.middle[newest] if high else None)
        return {"people": people, "cost": cost, "cost_note": self.cost_note(organization_id)}

    def high_years(self, organization_id):
        return [
            start
            for start, cost in self.costs.get(organization_id, {}).items()
            if cost > STAFF_COST_HIGH * self.middle[start]
        ]

    def cost_note(self, organization_id):
        """How to read the years that are far from the usual, and which cannot be worked out. None if there are none."""
        words = []
        if high := self.high_years(organization_id):
            newest = max(high)
            words.append(
                f"Unusually high in {year_ranges(high)}: more than {STAFF_COST_HIGH} times the middle organization "
                f"(${self.middle[newest]:,.0f} in {year_label(newest)}). {WHY_HIGH}"
            )
        if few := self.few.get(organization_id):
            words.append(
                f"Fewer than {STAFF_FEW} full-time equivalents in {year_ranges(few)}, so one person more or less moves the "
                "figure a lot."
            )
        if nobody := self.nobody.get(organization_id):
            words.append(
                f"No figure for {year_ranges(nobody)}: personnel spending is reported but no full-time equivalents, and "
                "nothing can be divided by zero."
            )
        return " ".join(words) or None


WHY_HIGH = (
    "This can happen when an organization pays people it does not count as its own staff, such as judges or election workers, "
    "pays benefits for other departments, has very few staff, or had its staff for only part of the year. It does not mean its own "
    "staff are paid this much."
)
