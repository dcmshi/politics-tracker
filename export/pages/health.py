"""health.json: what Ontario spends on health, what Ottawa sends, where the money goes, and services.

Four counts of partly the same dollars meet here and are never added: the ministries' accounts, the
accountability office's count by program, cash paid to hospitals, and the hospitals' own books.
"""

from collections import defaultdict

from export import headlines as say
from export.common import (
    answer,
    bar,
    breaks_of,
    cad,
    compared_stat,
    note,
    ranked,
    share,
    table,
    time_series,
    titled,
    whole,
    year_end,
    year_label,
)
from export.config import GOVERNMENTS, PANDEMIC_YEARS
from export.counts import difference, way_ref
from export.pages.spending import real_caveat

ONTARIO = "ontario"
TORONTO = "toronto"
SECTOR = "Health"
ACCOUNTS = "ontario_accounts"
PROGRAMS = "ontario.fao_spending"
HOSPITALS = "ontario.payments"
PAID = "public_accounts.transfers_by_province"
PLANNED = "health.major_transfers"
CITY_RETURN = "legislatures.fir_toronto"
AMBULANCES = "health.ambulance_response"
CITY_AMBULANCES = "health.toronto_ambulances"
# What the return calls each service, and the words for it here.
CITY_SERVICES = {
    "1010": "Public health",
    "1030": "Ambulances",
    "1035": "Ambulance dispatch",
    "1220": "Care homes and help for seniors",
}
# Kinds of call, most serious first: the levels of the Canadian Triage and Acuity Scale.
CALLS = {
    "SCA": "Sudden cardiac arrest",
    "CTAS 1": "Level 1: needs resuscitation",
    "CTAS 2": "Level 2: emergent",
    "CTAS 3": "Level 3: urgent",
    "CTAS 4": "Level 4: less urgent",
    "CTAS 5": "Level 5: not urgent",
}


def health(db):
    years = ontario_years(db)
    paid_hospitals = hospital_rows(db)
    public, private = care_homes(db)
    page = {
        "spending": spending(db, years),
        "transfer": transfer(db, years),
        "transfer_share": transfer_share(db, years),
        "agreements": agreements(db),
        **programs(db),
        "largest_hospitals": largest_hospitals(db, paid_hospitals),
        "hospitals": hospital_table(db, paid_hospitals),
        "institutions": institutions(db),
        "care_private": titled(private, say.care_homes(public, private)),
        "care_public": public,
        "city_services": city_services(db),
        "city_funding": city_funding(db),
        "ambulances": ambulances(db),
        "ambulance_trend": ambulance_trend(db),
        **ambulance_activity(db),
        "older_people": older_people(db),
    }
    newest = max((start for start, row in years.items() if row["spending"]), default=None)
    other_ways = (
        difference(db, ONTARIO, "spending", ACCOUNTS, newest, SECTOR) if newest and page["spending"] else None
    )
    return {
        **answer(page["spending"]),
        "stats": stats(db, years, paid_hospitals),
        **page,
        "differences": [other_ways] if other_ways else [],
        "notes": notes(db, page),
    }


# --- Ontario's spending and Ottawa's part --------------------------------------------------------


def ontario_years(db):
    """{April 1: spending, transfer and older people}: export/queries/health_ontario_year.sql."""
    if not db.has("raw.federal_transfers_by_province"):
        return {}
    return {row["year_start"]: row for row in db.rows("health_ontario_year")}


def spent(years):
    return {start: row["spending"] for start, row in years.items() if row["spending"]}


def spending(db, years):
    amounts = spent(years)
    if not amounts:
        return None
    block = time_series(
        [("health", "Ontario’s health ministries", ONTARIO, amounts)],
        "year",
        "cad",
        [
            way_ref(
                db,
                ACCOUNTS,
                year_end(max(amounts)),
                f"The ministries of health and long-term care together. {real_caveat(db, ONTARIO)}",
            )
        ],
        db,
    )
    return titled(block, say.per_person_trend(block, "health", "Ontario's health ministries' spending"))


def transfer(db, years):
    """The Canada Health Transfer as paid, then as expected for the years still to come."""
    paid = {start: row["health_transfer"] for start, row in years.items() if row["health_transfer"]}
    if not paid:
        return None
    planned = {}
    if db.has("raw.federal_major_transfers"):
        planned = {
            row["year_start"]: row["amount"]
            for row in db.rows("health_transfer_plan", {"province": GOVERNMENTS[ONTARIO].people_place})
            if row["is_plan"] and row["year_start"] > max(paid)
        }
    block = time_series(
        [
            ("paid", "Paid to Ontario", ONTARIO, paid),
            ("expected", "Expected", ONTARIO, planned),
        ],
        "year",
        "cad",
        [
            db.ref(PAID, year_end(max(paid))),
            *([db.ref(PLANNED, year_end(max(paid)))] if planned else []),
        ],
    )
    return titled(block, say.transfer(block))


def transfer_share(db, years):
    shares = {start: row["transfer_share"] for start, row in years.items() if row["transfer_share"]}
    if not shares:
        return None
    newest = max(shares)
    block = time_series(
        [("transfer", "Canada Health Transfer against health spending", ONTARIO, shares)],
        "year",
        "percent",
        [db.ref(PAID, year_end(newest)), way_ref(db, ACCOUNTS, year_end(newest))],
    )
    block["wholes"] = [whole(years[newest]["spending"], year_label(newest), ONTARIO)]
    subject = "The Canada Health Transfer, as a share of what Ontario's health ministries spent,"
    return titled(block, say.share_range(block, "transfer", subject))


def agreements(db):
    rows = db.rows("health_agreements") if db.has("core.payments") else []
    rows.sort(key=lambda row: (-row["year_start"].toordinal(), -row["amount"], row["program"] or ""))
    return table(
        [
            {
                "fiscal_year": year_label(row["year_start"]),
                "program": row["program"],
                "organization": row["organization"],
                "amount": cad(row["amount"]),
            }
            for row in rows
        ],
        [
            db.ref(
                "public_accounts.transfer_payments",
                None,
                "Paid by the federal health departments to the Government of Ontario, on top of the Canada Health Transfer. Agreements "
                "are renamed, so one can have several names.",
            )
        ],
    )


# --- Where Ontario's health money goes --------------------------------------------------------------


def programs(db):
    """The newest full year by program. Entries below zero are bookkeeping and are set apart in a note."""
    nothing = {"program_spending": None, "programs_vs_plan": None, "programs": None}
    db.setup("spending_by_year")
    rows = [row for row in db.rows("health_programs") if row["is_complete"]]
    if not rows:
        return nothing
    start = max(row["year_start"] for row in rows)
    rows = [row for row in rows if row["year_start"] == start]
    named = sorted(
        (row for row in rows if (row["actual"] or 0) > 0), key=lambda row: (-row["actual"], row["program"])
    )
    year, end = year_label(start), year_end(start)
    ref = db.ref(PROGRAMS, end)

    def label(row):
        # A catch-all has the same name in every ministry.
        return (
            f"{row['program']} ({row['organization']})"
            if row["program"] == "Other Programs"
            else row["program"]
        )

    bars = ranked(
        [bar(label(row), cad(row["actual"])) for row in named[: say.FULL_CHART]], "cad", year, [ref]
    )
    planned = [row for row in named if (row["budget"] or 0) > 0]
    planned.sort(key=lambda row: (-row["budget"], row["program"]))
    plan = {
        "headline": None,
        "fiscal_year": year,
        "scope": "Health programs",
        "budget_label": "Planned at start",
        "rows": [
            {"label": label(row), "budget": cad(row["budget"]), "actual": cad(row["actual"])}
            for row in planned[: say.FULL_CHART]
        ],
        "sources": [ref],
    }
    return {
        "program_spending": titled(bars, say.health_programs(bars)),
        "programs_vs_plan": titled(plan, say.under_budget(plan, "health programs")) if plan["rows"] else None,
        "programs": table(
            [
                {
                    "program": row["program"],
                    "organization": row["organization"],
                    "budget": cad(row["budget"]),
                    "actual": cad(row["actual"]),
                    "variance": share(row["actual"] / row["budget"] - 1)
                    if row["actual"] and (row["budget"] or 0) > 0
                    else None,
                }
                for row in sorted(rows, key=lambda row: (-(row["actual"] or 0), row["program"]))
            ],
            [ref],
        ),
    }


def offsets(db):
    """Programs of the newest full year booked below zero: money taken off, not spent."""
    db.setup("spending_by_year")
    rows = [row for row in db.rows("health_programs") if row["is_complete"]]
    newest = max((row["year_start"] for row in rows), default=None)
    return [row for row in rows if row["year_start"] == newest and (row["actual"] or 0) < 0]


# --- Hospitals and homes ---------------------------------------------------------------------------


def hospital_rows(db):
    """{hospital: its name, {year: amount} and changes}, from the ministry's payments."""
    if not db.has("core.payments"):
        return {}
    db.setup("vendor_key", "named")
    params = {"first": first_hospital_year(db)}
    if params["first"] is None:
        return {}
    found = {}
    for row in db.rows("health_hospitals", params):
        hospital = found.setdefault(
            row["hospital_key"],
            {
                "name": row["hospital"],
                "years": {},
                "change": row["change"],
                "real_change_per_person": row["real_change_per_person"],
            },
        )
        hospital["years"][row["year_start"]] = row["amount"]
    return found


def first_hospital_year(db):
    """The first year the hospitals are listed by name."""
    return min((row["year_start"] for row in db.rows("health_hospital_years")), default=None)


def hospital_ref(db):
    return db.ref(
        HOSPITALS,
        None,
        "What the health ministry paid each hospital corporation to run. Building projects, drugs and fees to doctors are left out. "
        "Earlier years list the money by region, so there is no figure for one hospital.",
    )


def newest_hospital_year(found):
    return max((start for hospital in found.values() for start in hospital["years"]), default=None)


def largest_hospitals(db, found):
    start = newest_hospital_year(found)
    if not start:
        return None
    paid = sorted(
        (
            (hospital["years"][start], hospital["name"])
            for hospital in found.values()
            if start in hospital["years"]
        ),
        key=lambda item: (-item[0], item[1]),
    )
    block = ranked(
        [bar(name, cad(amount)) for amount, name in paid[: say.FULL_CHART]],
        "cad",
        year_label(start),
        [hospital_ref(db)],
    )
    block["wholes"] = [whole(sum(amount for amount, _ in paid), year_label(start), ONTARIO)]
    text = "{name} got more operating money than any other hospital corporation in {period}: {value}"
    return titled(block, say.top_bar(block, text))


def hospital_table(db, found):
    newest = newest_hospital_year(found)
    if not newest:
        return None
    starts = sorted({start for hospital in found.values() for start in hospital["years"]})
    rows = [
        {
            "hospital": hospital["name"],
            "amounts": [cad(hospital["years"].get(start)) for start in starts],
            "change": share(hospital["change"]),
            "real_change_per_person": share(hospital["real_change_per_person"]),
            "renamed": hospital["change"] is None,
        }
        for _, hospital in sorted(
            found.items(), key=lambda item: (-(item[1]["years"].get(newest) or 0), item[0])
        )
    ]
    return {
        **table(rows, [hospital_ref(db)]),
        "headline": say.hospitals(rows, year_label(starts[0]), year_label(newest)),
        "years": [year_label(start) for start in starts],
    }


def institutions(db):
    """All hospitals and other health institutions together, from their own side."""
    if not db.has("raw.statcan_health_institutions"):
        return None
    rows = db.rows("health_institutions")
    lines = {"income": ("Income", "revenue"), "costs": ("Costs", "expense"), "pay": ("Of which pay", "pay")}
    block = time_series(
        [
            (key, label, ONTARIO, {row["year_start"]: row[column] for row in rows})
            for key, (label, column) in lines.items()
        ],
        "year",
        "cad",
        [db.ref("health.institutions")],
        partial_after=min((row["year_start"] for row in rows if row["is_preliminary"]), default=None),
        partial_label="Preliminary",
    )
    return titled(block, say.institutions(block))


def care_homes(db):
    """(publicly run, privately run): income and costs, on the same years so that the panels line up."""
    if not db.has("raw.statcan_residential_care"):
        return None, None
    found = {"public": {}, "private": {}}
    for row in db.rows("health_residential_care"):
        found[row["operator"]][row["year_start"]] = row
    days = {start for years in found.values() for start in years}
    if not days:
        return None, None
    blocks = []
    for years in found.values():
        lines = [
            (key, label, ONTARIO, {start: years.get(start, {}).get(column) for start in days})
            for key, label, column in (("income", "Income", "revenue"), ("costs", "Costs", "expense"))
        ]
        newest = max(years, default=max(days))
        blocks.append(
            time_series(lines, "year", "cad", [db.ref("health.residential_care", year_end(newest))])
        )
    return blocks[0], blocks[1]


# --- Toronto's services and how they do ---------------------------------------------------------------


def city_rows(db):
    return db.rows("health_city_services") if db.has("raw.fir_toronto") else []


def city_ref(db, start):
    return db.ref(
        CITY_RETURN,
        year_end(start),
        "Leaves out depreciation, and charges from other City services such as payroll.",
        basis="city_spending",
    )


def city_services(db):
    rows = city_rows(db)
    if not rows:
        return None
    amounts = defaultdict(dict)
    for row in rows:
        amounts[row["line"]][row["year_start"]] = row["cost"]
    newest = max(row["year_start"] for row in rows)
    order = sorted(amounts, key=lambda line: (-(amounts[line].get(newest) or 0), line))
    ref = city_ref(db, newest)
    ref["caveat"] = f"{ref['caveat']} {real_caveat(db, 'toronto')}".strip()
    block = time_series(
        [(f"service_{line}", CITY_SERVICES[line], "toronto", amounts[line]) for line in order],
        "year",
        "cad",
        [ref],
        db,
    )
    return titled(block, say.biggest_mover(block, "the City's health services"))


def city_funding(db):
    """Who paid for each service in the newest year. The City's part is what grants and fees leave."""
    rows = city_rows(db)
    if not rows:
        return None
    newest = max(row["year_start"] for row in rows)
    found = [
        {
            "service": CITY_SERVICES[row["line"]],
            "cost": cad(row["cost"]),
            "from_province": cad(row["from_province"]),
            "from_ottawa": cad(row["from_ottawa"]),
            "fees": cad(row["fees"]),
            # Grants can be for another year or for costs booked elsewhere, so they can exceed the cost.
            "city": cad(
                max(0, row["cost"] - sum(row[key] or 0 for key in ("from_province", "from_ottawa", "fees")))
            ),
        }
        for row in sorted(rows, key=lambda row: (-(row["cost"] or 0), row["line"]))
        if row["year_start"] == newest and row["cost"]
    ]
    block = {
        "headline": None,
        "fiscal_year": year_label(newest),
        "rows": found,
        "sources": [city_ref(db, newest)],
    }
    return titled(block, say.city_health(block)) if found else None


def ambulance_rows(db):
    """(source, rows) of the calls reached in time: the City's own file, else the Province's copy of it."""
    if db.has("raw.toronto_ambulance_response"):
        return CITY_AMBULANCES, db.rows("health_ambulance_city")
    if db.has("raw.ontario_ambulance_response"):
        return AMBULANCES, db.rows("health_ambulance", {"area": "Toronto"})
    return AMBULANCES, []


def ambulances(db):
    """Calls reached within the time the City set itself, newest year, most serious first."""
    source, rows = ambulance_rows(db)
    if not rows:
        return None
    newest = max(row["year_start"] for row in rows)
    shown = {row["severity"]: row for row in rows if row["year_start"] == newest}
    listed = [shown[kind] for kind in CALLS if kind in shown]

    def remark(row):
        target = f"; the City’s own target is {row['planned_share']:.0%}" if row["planned_share"] else ""
        return f"Within {row['target_minutes']} minutes{target}"

    block = ranked(
        [bar(CALLS[row["severity"]], share(row["actual_share"]), None, remark(row)) for row in listed],
        "percent",
        year_label(newest),
        [db.ref(source, year_end(newest))],
    )
    return titled(block, say.ambulances(listed, year_label(newest)))


# The kinds of call whose share is drawn over the years: those where minutes matter most.
URGENT = (("arrest", "SCA"), ("level_1", "CTAS 1"), ("level_2", "CTAS 2"))


def ambulance_trend(db):
    source, rows = ambulance_rows(db)
    if not rows:
        return None
    block = time_series(
        [
            (
                key,
                CALLS[kind],
                TORONTO,
                {row["year_start"]: row["actual_share"] for row in rows if row["severity"] == kind},
            )
            for key, kind in URGENT
        ],
        "year",
        "percent",
        [db.ref(source, year_end(max(row["year_start"] for row in rows)))],
    )
    return titled(block, say.ambulance_trend(block))


def ambulance_activity(db):
    """Calls and transports by year, and how long 9 of 10 of the most urgent calls waited."""
    rows = db.rows("health_ambulance_activity")
    ref = [db.ref(CITY_AMBULANCES, year_end(rows[-1]["year_start"]))] if rows else []
    calls = time_series(
        [
            (key, label, TORONTO, {row["year_start"]: row[key] for row in rows})
            for key, label in (("calls", "Emergency calls"), ("transports", "Patients transported"))
        ],
        "year",
        "count",
        ref,
    )
    wait = time_series(
        [
            (
                "wait",
                "Nine of ten calls reached within",
                TORONTO,
                {row["year_start"]: row["wait_seconds"] / 60 for row in rows if row["wait_seconds"]},
            )
        ],
        "year",
        "minutes",
        ref,
    )
    return {
        "ambulance_calls": titled(calls, say.ambulance_calls(calls)),
        "ambulance_wait": titled(wait, say.ambulance_wait(wait)),
    }


def older_people(db):
    rows = db.rows("health_older_people")
    block = time_series(
        [
            (key, label, ONTARIO, {row["day"].replace(month=1, day=1): row[key] for row in rows})
            for key, label in (("over_65", "Aged 65 or more"), ("over_80", "Aged 80 or more"))
        ],
        "year",
        "count",
        [db.ref("health.population_by_age", max((row["day"] for row in rows), default=None))],
    )
    return titled(block, say.older_people(block))


# --- Headline numbers and cautions ------------------------------------------------------------------


def stats(db, years, paid_hospitals):
    amounts = spent(years)
    totals = defaultdict(float)
    for hospital in paid_hospitals.values():
        for start, amount in hospital["years"].items():
            totals[start] += amount

    def accounts(end):
        return way_ref(db, ACCOUNTS, end)

    def total(start):
        return [whole(amounts[start], year_label(start), ONTARIO)]

    paid = {start: row["health_transfer"] for start, row in years.items() if row["health_transfer"]}
    return [
        *compared_stat("spending", "Ontario’s health ministries, spending", "cad", amounts, accounts),
        *compared_stat(
            "per_person",
            "Health spending per person, after inflation",
            "cad",
            {
                start: db.deflator.per_person(amount, ONTARIO, start, year_end(start))
                for start, amount in amounts.items()
            },
            accounts,
            lambda start: f"{year_label(start)}, in {db.deflator.base_year} dollars",
            wholes=total,
        ),
        *compared_stat(
            "transfer", "Canada Health Transfer to Ontario", "cad", paid, lambda end: db.ref(PAID, end)
        ),
        *compared_stat(
            "hospitals", "Operating money paid to hospitals", "cad", dict(totals), lambda _: hospital_ref(db)
        ),
    ]


def notes(db, page):
    found = [
        note(
            "Different counts of partly the same money",
            "Ontario’s accounts, its spending by program, cash paid to hospitals and the hospitals’ own books each count some of the "
            "same dollars. They are shown apart and never added.",
        ),
        note(
            "The transfer is not tied to health",
            "The Canada Health Transfer goes into Ontario’s general revenue. The share says how large it is next to health spending, not "
            "which services it paid for. In 1977 Ottawa also gave the provinces part of its income tax for health and education; Ottawa "
            "counts that as support for health, the provinces do not, and it is not in these figures.",
            "transfer_share",
        ),
        note(
            "The same money from the other side",
            "Most of this income is grants from the Province, which are already in Ontario’s spending above. Never add the two.",
            "institutions",
        ),
        note(
            "Not public spending",
            "The income includes what residents pay themselves. Homes for people with disabilities, mental illness or addictions are in it too, not only "
            "nursing homes. The figures say nothing about the quality of care.",
            "care_private",
        ),
        note(
            "Merged and renamed hospitals",
            "A hospital corporation that merged or took a new name is two rows, one before and one after, without a change over the years.",
            "hospitals",
        ),
        note(
            "What the shares mean",
            "Each ambulance service sets its own targets, so Toronto’s cannot be compared with another’s. A result is not a measure of the "
            "money spent.",
            "ambulances",
        ),
        *(
            [
                note(
                    "How the wait is timed",
                    "From when the dispatch centre gets the call to when a paramedic arrives. Nine of ten life-threatening calls were reached "
                    "within this time, and one of ten took longer.",
                    "ambulance_wait",
                )
            ]
            if page["ambulance_wait"]
            else []
        ),
    ]
    listed = db.rows("health_hospital_years") if page["hospitals"] else []
    if listed and listed[0]["year_start"].year in PANDEMIC_YEARS[1]:
        found.append(
            note(
                "The first year was unusual",
                f"The payments name each hospital only since {year_label(listed[0]['year_start'])}, one of {PANDEMIC_YEARS[0]}. "
                "A change measured from it can differ from one over a longer time.",
                "hospitals",
            )
        )
    if any((row["from_province"] or 0) > row["cost"] for row in (page["city_funding"] or {}).get("rows", [])):
        found.append(
            note(
                "Grants above the cost",
                "A grant can be for another year, or for costs the City books under other services, so one year’s grants can be more than "
                "a service cost.",
                "city_funding",
            )
        )
    taken_off = offsets(db)
    if taken_off:
        listed = " and ".join(
            f"{say.money(row['actual'])} under “{row['program']}” of the {row['organization']}"
            for row in taken_off
        )
        found.append(
            note(
                "Set apart: an accounting entry",
                f"The Financial Accountability Office books {listed}. It takes off money that the Province counts again when hospitals and care homes report "
                "their own books. It is not a cut and not money saved, so it is in no bar here, and the bars do not add up to the total.",
                "program_spending",
            )
        )
    if breaks_of(PROGRAMS):
        found.append(
            note(
                "One year only",
                " ".join(change.text for change in breaks_of(PROGRAMS)),
                "programs_vs_plan",
            )
        )
    return found
