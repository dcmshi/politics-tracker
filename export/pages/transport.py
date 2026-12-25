"""transportation.json: what the TTC costs and who pays, then GO, transport by government, projects and roads.

The TTC's figures come from two places that count differently and are never compared in one chart:
the City's yearly return (what running it cost, fares, grants and trips) and the City's budget files
(what council approved). difference_of() sets one year of both side by side in words.
"""

from collections import defaultdict
from datetime import date

from export import headlines as say
from export.common import (
    answer,
    bar,
    breaks,
    cad,
    cents,
    compared_stat,
    iso,
    named,
    note,
    ranked,
    share,
    stacked,
    table,
    time_series,
    titled,
    whole,
    year_after,
    year_end,
    year_label,
)
from export.config import (
    FARE_BASE_YEARS,
    GOVERNMENTS,
    LARGE_HIGHWAY,
    MIN_TRIPS,
    PANDEMIC_YEARS,
    TOP_PROJECTS,
    TRANSIT,
    TTC_BUDGET,
    TTC_EMPLOYER,
)
from export.config import SIGNAL_RULES as RULES
from export.counts import counted_row, way_ref
from export.pages.flags import marked_years, signal_entry
from export.pages.salaries import SOURCE as SALARY_LIST
from export.pages.spending import real_caveat
from export.pages.transit_funds import fund_blocks, fund_notes
from export.signals import SIGNALS, TRANSIT_NAMES, initiatives, rules
from export.sources import BASES, SOURCES

RETURN = "transport.municipal_transit"
BUDGET = "toronto.operating_budget"
CAPITAL = "toronto.capital_budget"
BUILDS = "ontario.ontario_builds"
FEDERAL_PROJECTS = "federal.infrastructure_projects"
CITY = "toronto"
CITY_NAME = "Toronto"
# The last year before the pandemic: what the TTC's cost, trips and pay list are compared with.
BEFORE = date(min(PANDEMIC_YEARS[1]) - 1, 1, 1)
# How each government's spending on transport is counted: the way that names organizations.
WAYS = {"federal": "federal_departments", "ontario": "ontario_accounts", "toronto": "city_spending"}
REASONS = {
    "State of Good Repair": "Keeping what there is in good repair",
    "Service Improvement and Enhancement": "Better service",
    "Growth Related": "Growth",
    "Legislated": "Required by law or for safety",
    "Health and Safety": "Required by law or for safety",
}


def transportation(db):
    years = ttc_years(db)
    page = {
        "ttc_who_pays": who_pays(db, years),
        "ttc_cost_index": cost_index(db, years),
        "ttc_trips_index": trips_index(db, years),
        "ttc_net_cost": net_cost(db, years),
        **funding(db),
        "ttc_against_past": against_past(db, years),
        "transit_compared": compared(db),
        "transit_tests": tests_table(db),
        "ttc_budget": budget(db),
        "ttc_budget_changes": budget_changes(db, years),
        "ttc_capital": capital(db),
        "ttc_projects": plan(db),
        "ttc_pay": pay_list(db),
        **ttc_signals(db),
        "ttc_contracts": contracts(db),
        "ttc_audits": audits(db),
        "go_subsidy": go_subsidy(db),
        "trips_monthly": trips_monthly(db),
        "transit_projects": transit_projects(db),
        "organizations": organizations(db),
        **late_projects(db),
        "highways": highways(db),
        "gas_tax": gas_tax(db),
        **fund_blocks(db),
    }
    page["ttc_cost_index"] = titled(
        page["ttc_cost_index"], say.cost_and_trips(page["ttc_cost_index"], page["ttc_trips_index"])
    )
    return {
        **answer(page["ttc_who_pays"]),
        "stats": stats(db, years),
        **page,
        "differences": differences(db, years),
        "notes": notes(db),
    }


# --- The TTC in the City's yearly return ------------------------------------------------


def ttc_years(db):
    """{January 1: its row of transport_transit_costs.sql}."""
    if not db.has("raw.ontario_municipal_transit"):
        return {}
    rows = db.rows("transport_transit_costs", {"municipality_id": TRANSIT[CITY]})
    return {date(row["year"], 1, 1): row for row in rows}


def return_ref(db, end=None, extra=""):
    return db.ref(RETURN, end, extra=extra)


LEFT_OUT = "The cost leaves out depreciation and interest, so what a trip really costs is higher."


def with_trips(years):
    return {start: row for start, row in years.items() if row["trips"]}


def who_pays(db, years):
    """Cost of one trip, in the part fares pay and the rest: shares in one view, dollars in the other."""
    found = with_trips(years)
    if not found:
        return None
    block = stacked(
        [
            ("fares", "Paid by riders", {start: row["fares"] / row["trips"] for start, row in found.items()}),
            (
                "rest",
                "Not covered by fares",
                {start: row["net_cost_per_trip"] for start, row in found.items()},
            ),
        ],
        "year",
        [return_ref(db, year_end(max(found)), LEFT_OUT)],
        "cad_each",
    )
    block["wholes"] = [whole(found[max(found)]["operating_cost"], year_label(max(found)), CITY)]
    return titled(block, say.ride(block, iso(BEFORE)))


def real(db, amount, start):
    """Dollars of the newest full year of prices. None where prices are not known."""
    factor = db.deflator.factor(CITY, start, year_end(start))
    return amount * factor if factor and amount is not None else None


def against_before(values):
    """Each year as a share of the last year before the pandemic. {} when that year is missing."""
    base = values.get(BEFORE)
    return {start: value / base for start, value in values.items() if value is not None} if base else {}


def cost_index(db, years):
    found = with_trips(years)
    cost = {start: row["operating_cost"] for start, row in found.items()}
    return (
        time_series(
            [
                ("published", "As published", CITY, against_before(cost)),
                (
                    "constant",
                    "After inflation",
                    CITY,
                    against_before({start: real(db, value, start) for start, value in cost.items()}),
                ),
            ],
            "year",
            "percent",
            [return_ref(db, year_end(max(found)), LEFT_OUT), db.ref("reference.cpi", money=False)],
        )
        if found
        else None
    )


def trips_index(db, years):
    found = with_trips(years)
    return (
        time_series(
            [("trips", "Trips", CITY, against_before({start: row["trips"] for start, row in found.items()}))],
            "year",
            "percent",
            [db.ref(RETURN, year_end(max(found)), money=False)],
        )
        if found
        else None
    )


def net_cost(db, years):
    found = with_trips(years)
    if not found or not db.deflator.base_year:
        return None
    each = {start: row["net_cost_per_trip"] for start, row in found.items()}
    block = time_series(
        [
            ("nominal", "As published", CITY, each),
            (
                "constant",
                f"In {db.deflator.base_year} dollars",
                CITY,
                {start: real(db, value, start) for start, value in each.items()},
            ),
        ],
        "year",
        "cad_each",
        [return_ref(db, year_end(max(found)), LEFT_OUT), db.ref("reference.cpi", money=False)],
    )
    text = "After inflation, what fares left to pay went from {before} a trip in {start} to {now} in {end}"
    return titled(block, say.real_each(block, iso(BEFORE), text))


PAYERS = (("toronto", "City, other"), ("ontario", "Ontario"), ("federal", "Federal"))


def funding(db):
    """Dollars per resident from each government, running costs and building apart."""
    result = {"ttc_running_funding": None, "ttc_building_funding": None}
    if not db.has("raw.ontario_municipal_transit"):
        return result
    amounts = defaultdict(lambda: defaultdict(dict))
    params = {"municipality_id": TRANSIT[CITY], "people_place": GOVERNMENTS[CITY].people_place}
    for row in db.rows("transport_transit_funding", params):
        payer = CITY if row["payer"] == "city_and_other_income" else row["payer"]
        amounts[row["purpose"]][payer][date(row["year"], 1, 1)] = row["per_resident"]
    for field, purpose, sentence in (
        ("ttc_running_funding", "operating", say.running_paid),
        ("ttc_building_funding", "capital", say.building_paid),
    ):
        lines = [(key, label, key, amounts[purpose][key]) for key, label in PAYERS if amounts[purpose][key]]
        if lines:
            newest = max(day for *_, values in lines for day in values)
            block = time_series(
                lines,
                "year",
                "cad",
                [
                    return_ref(db, year_end(newest)),
                    db.ref("reference.population_toronto", money=False),
                ],
            )
            result[field] = titled(block, sentence(block))
    return result


SUFFIXES = {"R": "Region", "Co": "County"}


def place_name(published):
    """'York R' -> 'York Region'; 'Toronto C' -> 'Toronto'."""
    name, _, kind = published.rpartition(" ")
    if kind in SUFFIXES:
        return f"{name} {SUFFIXES[kind]}"
    return name if kind in {"C", "T", "Tp", "M", "V", "ST"} else published


def comparable(db):
    if not db.has("raw.ontario_municipal_transit"):
        return []
    params = {"municipality_id": TRANSIT[CITY], "min_trips": MIN_TRIPS}
    return [{**row, "name": place_name(row["municipality"])} for row in db.rows("transport_compared", params)]


def compared(db):
    """Cost left after fares for a trip, in each larger Ontario service. An order by cost, lowest first."""
    rows = [row for row in comparable(db) if row["status"] == "usable"]
    if not rows:
        return None
    start = rows[0]["year_start"]
    block = ranked(
        [
            bar(
                row["name"],
                cents(row["net_cost_per_trip"]),
                CITY if row["municipality_id"] == TRANSIT[CITY] else None,
                f"{row['trips'] / 1e6:,.1f} million trips, {row['share_from_fares']:.0%} of the cost from fares",
            )
            for row in rows
        ],
        "cad_each",
        year_label(start),
        [return_ref(db, year_end(start), LEFT_OUT)],
    )
    return titled(
        block,
        say.place_among(
            block, CITY_NAME, f"Ontario services with {MIN_TRIPS / 1e6:.0f} million trips or more"
        ),
    )


def signal_tests(db):
    """Both transit tests for every service of the newest year, as the two signals apply them."""
    if not db.has("raw.ontario_municipal_transit"):
        return []
    db.setup("transit_tests")
    newest = db.con.execute(
        "SELECT max(year) FROM transit_tests WHERE municipality_id = ?", [TRANSIT[CITY]]
    ).fetchone()[0]
    rows = db.rows("transit_tests", {"year": newest, **rules("fare_share_fall")})
    return [{**row, "name": place_name(row["municipality"])} for row in rows]


FARE_YEARS = f"{FARE_BASE_YEARS[0]} to {FARE_BASE_YEARS[1]}"


def against_past(db, years):
    """The part of the TTC's cost that fares pay, beside its average before the pandemic and the middle of the others."""
    ours = next((row for row in db.once(signal_tests) if row["municipality_id"] == TRANSIT[CITY]), None)
    if not ours or ours["base_share"] is None:
        return None
    middle = {
        date(year, 1, 1): value
        for year, value in db.con.execute("SELECT DISTINCT year, middle_share FROM transit_tests").fetchall()
        if year <= ours["year"]
    }
    found = {start: row["share_from_fares"] for start, row in years.items() if row["share_from_fares"]}
    block = time_series(
        [
            ("toronto", "TTC", CITY, found),
            ("average", f"TTC average, {FARE_YEARS}", CITY, dict.fromkeys(found, ours["base_share"])),
            ("middle", "Middle of the larger Ontario services", CITY, middle),
        ],
        "year",
        "percent",
        [return_ref(db, year_end(max(found)), LEFT_OUT)],
    )
    block["wholes"] = [whole(ours["operating_cost"], str(ours["year"]), CITY)]
    return titled(block, say.against_past(block, FARE_YEARS))


def tests_table(db):
    rows = db.once(signal_tests)
    return table(
        [
            {
                "municipality": row["name"],
                "trips": round(row["trips"]),
                "fare_share": share(row["share_from_fares"]),
                "fare_share_before": share(row["base_share"]),
                "fall": share(row["fall"]),
                "below_past": row["below_past"],
                "net_cost_per_trip": cents(row["net_cost_per_trip"]),
                "above_peers": row["above_peers"],
            }
            for row in rows
        ],
        [return_ref(db, year_end(date(rows[0]["year"], 1, 1)), LEFT_OUT)] if rows else [],
    )


def signal_notes(db):
    """Where the lines of the two transit signals come from, and how many services are past them."""
    rows = db.once(signal_tests)
    if not rows:
        return []
    before = db.rows("transit_fare_changes", {**rules("fare_share_fall"), "base_last": FARE_BASE_YEARS[1]})[0]
    held = [row for row in rows if row["base_share"] is not None]
    below = [row for row in held if row["below_past"]]
    above = [row["name"] for row in rows if row["above_peers"]]
    year = rows[0]["year"]
    furthest = max(below, key=lambda row: row["fall"], default={})
    ours = f"In {year}, {len(below)} of {len(held)} services were that far below their average"
    if len(below) > 1 and furthest.get("municipality_id") == TRANSIT[CITY]:
        ours += ", the TTC the furthest"
    return [
        note(
            "How unusual the fall is",
            f"The signal is raised by a fall of more than {RULES['fare_share_fall'] * 100:.1f} percentage points below a service’s own average. "
            f"From {before['first_year']} to {before['last_year']}, {before['large_falls']} of {before['changes']} changes from one year to the "
            f"next were falls that large. {ours}.",
            "ttc_against_past",
        ),
        note(
            "Where the line is",
            f"In {year} a trip cost {say.each(rows[0]['middle_net_cost'])} beyond fares in the middle service, and the highest quarter began at "
            f"{say.each(rows[0]['high_net_cost'])}. The signal is raised above that"
            + (f": {say.and_list(above)}." if above else "; no service is."),
            "transit_compared",
        ),
    ]


# --- The TTC in the City's budgets --------------------------------------------------------


def budgets(db):
    """{January 1: approved operating budget}, regular service and Wheel-Trans together."""
    return {
        row["year_start"]: row["budget"]
        for row in db.rows("transport_ttc_budget", {"organization": TTC_BUDGET})
    }


def budget(db):
    years = budgets(db)
    if not years:
        return None
    block = time_series(
        [("budget", "Approved operating budget", CITY, years)],
        "year",
        "cad",
        [
            db.ref(
                BUDGET,
                year_end(max(years)),
                "The TTC's regular service and Wheel-Trans together, before fares and grants. What the City approved, not what was spent.",
                real_caveat(db, CITY),
            )
        ],
        db,
    )
    return titled(block, say.per_person_trend(block, "budget", "The TTC's approved operating budget"))


def budget_changes(db, years):
    """Each year's change in the TTC's budget, beside those in prices, in trips and in what running it cost."""
    found = budgets(db)
    if not found:
        return None

    def changed(values, start):
        before = year_after(start, -1)
        return share(values[start] / values[before] - 1) if values.get(start) and values.get(before) else None

    over = [start for start in found if year_end(start) <= db.last_day]
    prices = {start: db.deflator.prices(CITY, start, year_end(start)) for start in over}
    trips = {start: row["trips"] for start, row in years.items()}
    costs = {start: row["operating_cost"] for start, row in years.items()}
    rows = [
        {
            "year": year_label(start),
            "budget": cad(found[start]),
            "budget_change": changed(found, start),
            "prices_change": changed(prices, start),
            "trips_change": changed(trips, start),
            "cost_change": changed(costs, start),
        }
        for start in sorted(found, reverse=True)
    ]
    return table(
        rows,
        [
            db.ref(BUDGET, year_end(max(found)), ""),
            *([return_ref(db, year_end(max(years)))] if years else []),
            db.ref("reference.cpi", money=False),
        ],
    )


def capital(db):
    """The TTC's building budget of each year by the City's reason for the work."""
    if not db.has("raw.toronto_capital_by_ward"):
        return None
    amounts = defaultdict(lambda: defaultdict(float))
    for row in db.rows("transport_ttc_capital", {"organization": TTC_BUDGET}):
        amounts[REASONS.get(row["reason"], row["reason"])][row["year_start"]] += row["amount"]
    order = dict.fromkeys([*REASONS.values(), *sorted(amounts)])
    lines = [
        (f"reason_{place + 1}", reason, amounts[reason])
        for place, reason in enumerate(order)
        if reason in amounts
    ]
    if not lines:
        return None
    newest = max(day for _, _, values in lines for day in values)
    block = stacked(
        lines,
        "year",
        [
            db.ref(
                CAPITAL,
                year_end(newest),
                "The budget approved for each year, not what was spent. The City has given the reason for the work only since "
                f"{min(day for _, _, values in lines for day in values).year}.",
            )
        ],
    )
    return titled(block, say.shares(block, "the TTC’s building budget"))


def plan(db):
    if not db.has("raw.toronto_capital_by_ward"):
        return None
    rows = db.rows("transport_ttc_plan", {"organization": TTC_BUDGET})
    if not rows:
        return None
    first = rows[0]["plan_year"]
    block = ranked(
        [bar(row["project"], cad(row["amount"])) for row in rows[: say.FULL_CHART]],
        "cad",
        f"{first} to {first + 9}",
        [
            db.ref(
                CAPITAL,
                date(first, 12, 31),
                "Names are the City's. The plan says what is meant to be spent, not what each piece of work was first expected to cost.",
            )
        ],
    )
    block["wholes"] = [whole(sum(row["amount"] for row in rows), f"{first} to {first + 9}", CITY)]
    text = "The largest item in the TTC’s ten-year building plan is “{name}”, at {value}"
    return titled(block, say.top_bar(block, text))


def pay_list(db):
    """TTC staff on Ontario's salary disclosure: how many, never who."""
    rows = db.rows("transport_ttc_pay", {"employer": TTC_EMPLOYER}) if db.has("core.public_salaries") else []
    if not rows:
        return None
    block = time_series(
        [
            (
                "listed",
                "Paid $100,000 or more",
                CITY,
                {row["year_start"]: row["listed"] for row in rows},
            ),
            (
                "indexed",
                "Paid $100,000 or more in 1996 buying power",
                CITY,
                {row["year_start"]: row["indexed"] for row in rows},
            ),
        ],
        "year",
        "count",
        [
            db.ref(
                SALARY_LIST,
                None,
                "The $100,000 line has never moved, so raises, overtime and back pay bring people onto the list each year. "
                f"Pay of everyone the TTC has on it came to {say.money(rows[-1]['total_salary'])} in {rows[-1]['year_start'].year}.",
            )
        ],
    )
    return titled(block, say.employer_listed(block, "The TTC", iso(BEFORE)))


# --- Signals, contracts and audits ---------------------------------------------------------


def ttc_signals(db):
    """What the closer-look page says about the TTC, with the same rules and words."""
    nothing = {"signals": None, "initiatives": None, "marked_years": marked_years()}
    names = (
        {
            row[0]
            for row in db.con.execute(
                "SELECT organization_id FROM core.organization_names WHERE level = ? AND published_name = ?",
                [CITY, TRANSIT_NAMES[CITY]],
            ).fetchall()
        }
        if db.has("core.organization_names")
        else set()
    )
    found = [
        row
        for row in db.once(initiatives) or []
        if row["level"] == CITY
        and (row["organization_id"] in names or row["organization"] == TRANSIT_NAMES[CITY])
    ]
    if not found:
        return nothing
    entries = [signal_entry(db, signal, found, nothing["marked_years"]) for signal in SIGNALS]
    return {**nothing, "signals": [entry for entry in entries if entry], "initiatives": found}


def contracts(db):
    if not db.has("core.contracts"):
        return None
    db.setup("named")
    return table(
        [
            {
                "contract_date": iso(row["contract_date"]),
                **named(row, "organization"),
                **named(row, "vendor"),
                "description": row["description"],
                "value": cad(row["value"]),
                "procurement_method": row["procurement_method"],
            }
            for row in db.rows("transport_ttc_contracts")
        ],
        [db.ref("toronto.awarded_contracts"), db.ref("toronto.non_competitive_contracts")],
    )


def audits(db):
    """Titles and dates of the auditor general's reports about the TTC. Their findings are not read here."""
    if not db.has("raw.auditor_reports"):
        return None
    rows = db.rows("transport_ttc_audits")
    return table(
        [{**row, "published": iso(row["published"])} for row in rows], [db.ref("reports.auditor_reports")]
    )


# --- GO, trips and projects ------------------------------------------------------------------


def go_subsidy(db):
    if not db.has("raw.transit_monthly"):
        return None
    rows = db.rows("transport_go_subsidy")
    if not rows:
        return None
    end = year_end(rows[-1]["year_start"])
    block = time_series(
        [
            (
                "subsidy",
                "Ontario’s subsidy for each trip",
                "ontario",
                {row["year_start"]: row["subsidy_per_trip"] for row in rows},
            ),
            (
                "fares",
                "Fares and other income for each trip",
                "ontario",
                {row["year_start"]: row["fares_per_trip"] for row in rows},
            ),
        ],
        "year",
        "cad_each",
        [
            db.ref(
                "ontario.fao_spending",
                end,
                "The subsidy also pays for work that carries no riders, such as the fare card and lines being made ready, so the "
                "figure for each trip is an upper limit.",
            ),
            db.ref("transport.transit_fares", end, "Metrolinx is GO Transit and the airport train."),
        ],
        events=breaks("ontario.fao_spending", "subsidy"),
    )
    return titled(block, say.go_subsidy(block))


AGENCIES = {"TTC": "The TTC", "Metrolinx": "Metrolinx", "Canada": "All transit in Canada"}


def trips_monthly(db):
    lines = defaultdict(dict)
    for row in db.rows("transport_trips"):
        lines[row["geography"]][row["month"]] = row["trips"]
    block = time_series(
        [(key.lower(), name, None, lines[key]) for key, name in AGENCIES.items() if lines[key]],
        "month",
        "count",
        [db.ref("transport.transit_trips")],
    )
    return titled(block, say.trips_by_agency(block))


def transit_projects(db):
    rows = big_projects(db)
    priced = [row for row in rows if row["total_cost"]][:TOP_PROJECTS]
    block = ranked(
        [
            bar(
                row["title"],
                cad(row["total_cost"]),
                None,
                ", ".join(filter(None, [row["municipality"], row["status"]])),
            )
            for row in priced
        ],
        "cad",
        "Newest list",
        [
            db.ref(
                BUILDS,
                None,
                "One cost for each project, as it stands now. The first estimate is not published, so growth in cost cannot be shown.",
            )
        ],
    )
    return titled(
        block, say.top_bar(block, "The costliest transit project on Ontario’s list is {name}, at {value}")
    )


def big_projects(db):
    return (
        db.rows("transport_big_projects", {"municipality": CITY_NAME})
        if db.has("core.infrastructure_projects")
        else []
    )


# --- Transport by government, projects finished late, roads, gas tax ---------------------------


def organizations(db):
    """Who spends each government's transport money, newest year. One at a time: never added."""
    blocks = []
    for level, way in WAYS.items():
        basis = BASES[way]
        years = defaultdict(list)
        params = {"source": basis.source, "measure": basis.measure, "leaves_out": list(basis.leaves_out)}
        for row in db.rows("transport_organizations", params):
            if row["amount"] and row["amount"] > 0:
                years[row["year_start"]].append(row)
        done = [start for start in years if year_end(start) <= db.last_day]
        if not done:
            continue
        start = max(done)
        block = ranked(
            [bar(row["organization"], cad(row["amount"])) for row in years[start]],
            "cad",
            year_label(start),
            [way_ref(db, way, year_end(start))],
        )
        block["wholes"] = [whole(sum(row["amount"] for row in years[start]), year_label(start), level)]
        subject = f"{GOVERNMENTS[level].mid_name} spending on transportation and infrastructure"
        blocks.append({"level": level, **titled(block, say.top_share(block, subject))})
    return blocks or None


def late_projects(db):
    nothing = {"late_projects": None, "late_project_list": None}
    if not db.has("raw.federal_infrastructure_projects"):
        return nothing
    rows = db.rows("transport_finished_late", {"months_late": RULES["months_late"]})
    if not rows:
        return nothing
    kinds = defaultdict(lambda: {"projects": 0, "late": 0})
    for row in rows:
        kinds[row["category"]]["projects"] += 1
        kinds[row["category"]]["late"] += row["is_late"]
    source = db.ref(
        FEDERAL_PROJECTS,
        None,
        "The planned date is the newest one published. It can have been moved during the work, so delays are a lower limit. No first "
        "estimate of the cost is published.",
        money=False,
    )
    block = ranked(
        [
            bar(
                name,
                share(found["late"], found["projects"]),
                None,
                f"{found['late']:,} of {found['projects']:,} finished projects",
            )
            for name, found in sorted(kinds.items(), key=lambda item: (-item[1]["projects"], item[0]))
        ],
        "percent",
        "Projects with a planned and an actual end",
        [source],
    )
    late = [row for row in rows if row["is_late"]]
    return {
        "late_projects": titled(block, say.finished_late(kinds.values(), RULES["months_late"])),
        "late_project_list": table(
            [
                {
                    "title": row["title"],
                    "category": row["category"],
                    "recipient": row["recipient"],
                    "province": row["province"],
                    "planned_end": iso(row["forecast_end"]),
                    "actual_end": iso(row["actual_end"]),
                    "months_late": row["months_late"],
                    "total_cost": cad(row["total_eligible_cost"]),
                }
                for row in late
            ],
            [db.ref(FEDERAL_PROJECTS)],
        ),
    }


def highways(db):
    """Contracts by range of cost: a count, since ranges cannot be added up."""
    if not db.has("raw.ontario_highway_program"):
        return None
    rows = db.rows("transport_highways")
    ranges = defaultdict(lambda: defaultdict(int))
    for row in rows:
        ranges[row["cost_low"], row["cost_high"]][row["status"]] += row["contracts"]
    published = rows[0]["published"]

    def words(low, high):
        if high is None:
            return f"Over {say.money(low)}"
        return f"{say.money(low)} to {say.money(high)}" if low else f"Up to {say.money(high)}"

    block = ranked(
        [
            bar(
                words(low, high),
                sum(found.values()),
                None,
                ", ".join(f"{count:,} {status.lower()}" for status, count in sorted(found.items())),
            )
            for (low, high), found in sorted(ranges.items(), key=lambda item: item[0][0])
        ],
        "count",
        f"Program of {published:%B} {published.year}",
        [db.ref("transport.highway_programs", published)],
    )
    return titled(block, say.large_highways(rows, LARGE_HIGHWAY))


def gas_tax(db):
    """The Province's gas tax money for transit in the newest year, by municipality, beside the year before."""
    if not db.has("raw.ontario_municipal_transit"):
        return None
    years = defaultdict(dict)
    names = {}
    for row in db.rows("transport_gas_tax"):
        years[row["year"]][row["municipality_id"]] = row
        names[row["municipality_id"]] = place_name(row["municipality"])
    if not years:
        return None
    last = max(years)
    return table(
        [
            {
                "municipality": names[key],
                "year": str(last),
                "amount": cad(row["amount"]),
                "share": share(row["share"]),
                "prior_amount": cad(years.get(last - 1, {}).get(key, {}).get("amount")),
            }
            for key, row in years[last].items()
        ],
        [
            return_ref(
                db,
                date(last, 12, 31),
                "Money counted as income in the year. A municipality may keep part of an allocation for later, so this is not the yearly allocation.",
            )
        ],
    )


# --- Headline numbers, other ways of counting and cautions -----------------------------------------


def stats(db, years):
    found = with_trips(years)

    def ref(end):
        return return_ref(db, end)

    def cost(start):
        return [whole(years[start]["operating_cost"], year_label(start), CITY)]

    approved = budgets(db)
    return [
        *compared_stat(
            "ttc_net_cost_per_trip",
            "TTC cost per trip not covered by fares",
            "cad_each",
            {start: row["net_cost_per_trip"] for start, row in found.items()},
            ref,
            convert=cents,
            wholes=cost,
        ),
        *compared_stat(
            "ttc_fare_share",
            "Part of the TTC’s running cost paid by fares",
            "percent",
            {start: row["share_from_fares"] for start, row in years.items() if row["share_from_fares"]},
            ref,
            convert=share,
            wholes=cost,
        ),
        *compared_stat(
            "ttc_trips",
            "TTC trips",
            "count",
            {start: row["trips"] for start, row in found.items()},
            lambda end: db.ref(RETURN, end, money=False),
            convert=round,
        ),
        *compared_stat(
            "ttc_cost",
            "Cost of running the TTC",
            "cad",
            {start: row["operating_cost"] for start, row in years.items()},
            ref,
        ),
        *compared_stat(
            "ttc_budget",
            "TTC operating budget approved",
            "cad",
            approved,
            lambda end: db.ref(BUDGET, end, "What the City approved, not what was spent."),
        ),
    ]


def differences(db, years):
    """One year of the TTC counted each way, beside the two charts a reader could set against each other."""
    approved = budgets(db)
    accounts = {
        row["year_start"]: row
        for row in db.rows("transport_ttc_accounts", {"leaves_out": list(BASES["city_spending"].leaves_out)})
    }
    shared = sorted(years.keys() & approved.keys() & accounts.keys())
    if not shared:
        return []
    start = shared[-1]
    amounts = {
        "transit_accounts": years[start]["operating_cost"],
        "city_budget": approved[start],
        "city_spending": accounts[start]["without_depreciation"],
        "city_accounts": accounts[start]["with_depreciation"],
    }
    result = []
    for about, here in (("ttc_cost_index", "transit_accounts"), ("ttc_budget", "city_budget")):
        order = [here, *(key for key in amounts if key != here)]
        result.append(
            {
                "about": about,
                "level": CITY,
                "subject": "The TTC's running costs",
                "rows": [
                    counted_row(key, start, amounts[key], here=key == here) for key in order if amounts[key]
                ],
            }
        )
    return result


def notes(db):
    found = [
        note(
            "What this page cannot show",
            "The TTC and Metrolinx publish more on their own sites, but do not allow it to be used elsewhere without written consent, so "
            "none of it is here. The history of what each line was expected to cost is therefore limited to Ontario’s project list, which "
            "gives one cost and no first estimate, and to the City’s reports.",
        ),
        note(
            "A closer look, not a verdict",
            "High or rising cost has ordinary reasons: trains run whether or not they are full, and holding fares down is a policy "
            "decision. These figures show where to ask questions. They do not show money wasted.",
        ),
        note(
            "No budget beside what was spent",
            f"The City publishes the TTC’s budget and its costs in files that count differently ({SOURCES[BUDGET]['name']} and its yearly "
            "return), so they are not set against each other here. Its reports on budget against spending are saved as PDFs and not read yet.",
            "ttc_budget",
        ),
        note(
            "Only years that can be compared",
            "In earlier years the return leaves the Province’s gas tax money out of the grants, which would make the City’s part look larger "
            "than it was.",
            "ttc_running_funding",
        ),
    ]
    others = [row for row in comparable(db) if row["status"] != "usable"]
    if others:
        reasons = {
            "fares above cost": "its return gives fares above its whole cost",
            "not filed": "its return for the year is not in yet or lacks a line",
        }
        listed = "; ".join(
            f"{row['name']} ({reasons[row['status']]})" for row in sorted(others, key=lambda row: row["name"])
        )
        found.append(note("Left out", f"{listed}.", "transit_compared"))
    found += signal_notes(db)
    found += fund_notes(db)
    found.append(
        note(
            "Services differ",
            "A subway, a big-city bus and a rural bus do different work. This places Toronto among others; it does not rank how well they are run.",
            "transit_compared",
        )
    )
    found.append(
        note(
            "Whole organizations, not only transport",
            "This site puts each organization in one sector. The federal total therefore takes in the post office, and a department that "
            "also pays for housing and water projects.",
            "organizations",
        )
    )
    if db.has("core.contracts"):
        buyers = db.rows("transport_ttc_buyers", {"organization": TTC_BUDGET})[0]
        own = f"{buyers['own_contracts']:,}" if buyers["own_contracts"] else "none"
        found.append(
            note(
                "The TTC’s own contracts are not published as data",
                f"The TTC buys for itself. Of the {buyers['organizations']:,} City bodies on the City’s two contract lists, it has {own}. Listed "
                "here is only what other City divisions bought that names the TTC, mostly roadwork around streetcar tracks.",
                "ttc_contracts",
            )
        )
    projects = big_projects(db)
    if projects and projects[0]["without_cost_there"]:
        row = projects[0]
        found.append(
            note(
                "Most have no cost",
                f"{row['without_cost_there']:,} of the {row['listed_there']:,} transit projects in Toronto on this list publish no cost; "
                f"{row['building_without_cost']:,} of those are under construction.",
                "transit_projects",
            )
        )
    return found
