"""Staff of an organization in the explorer: full-time equivalents, and what each costs."""

from collections import defaultdict
from statistics import median

from export import headlines as say
from export.common import time_series
from export.config import STAFF_COST_LIMIT, STAFF_COST_TYPE, STAFF_MINIMUM


class Staff:
    """Every organization's staff, from one source.

    Only spending on personnel is divided by staff: total spending mixes in money passed on to
    others. ``categories`` is {organization: {year: {type of spending: dollars}}}, from
    ``spending_source``.
    """

    def __init__(self, db, level, source, categories, spending_source):
        self.db, self.level, self.source, self.spending_source = db, level, source, spending_source
        self.fte = defaultdict(lambda: defaultdict(dict))  # {organization: {measure: {year: staff}}}
        for row in db.rows("explore_staff", {"source": source}):
            staff = row["fte"]
            # Tenths matter only to the smallest organizations.
            self.fte[row["organization_id"]][row["measure"]][row["year_start"]] = (
                round(staff, 1) if staff < 100 and staff % 1 else round(staff)
            )
        costs = defaultdict(dict)  # {year: {organization: dollars for each full-time equivalent}}
        for organization_id, measures in self.fte.items():
            for start, staff in measures["actual"].items():
                spent = categories.get(organization_id, {}).get(start, {}).get(STAFF_COST_TYPE)
                if spent and staff >= STAFF_MINIMUM:
                    costs[start][organization_id] = spent / staff
        middle = {start: median(found.values()) for start, found in costs.items()}
        self.costs = {
            start: {key: cost for key, cost in found.items() if 0 < cost <= STAFF_COST_LIMIT * middle[start]}
            for start, found in costs.items()
        }
        self.too_high = {
            key
            for start, found in costs.items()
            for key, cost in found.items()
            if cost > STAFF_COST_LIMIT * middle[start]
        }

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
                    {
                        start: found[organization_id]
                        for start, found in self.costs.items()
                        if organization_id in found
                    },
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
            cost["headline"] = say.staff_cost(cost, name)
        return {
            "people": people,
            "cost": cost,
            "cost_note": COST_NOTE if organization_id in self.too_high else None,
        }


COST_NOTE = (
    "Years are left out in which personnel spending is more than twice what is usual for each full-time equivalent. That "
    "happens when an organization pays people it does not count as its own staff, such as judges or election workers, pays "
    "benefits for other departments, or had its staff for only part of the year."
)
