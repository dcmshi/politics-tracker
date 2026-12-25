"""Blocks of transportation.json from sources the browser step fetched: the TTC's trips since 1985, and what two federal
funds set aside for each city.

The funds' figures are allocations. A city's own books count the same money as income when it is used, and the federal
accounts as transfers, so nothing here is added to either.
"""

from datetime import date
from itertools import pairwise

from export import headlines as say
from export.common import (
    bar,
    cad,
    note,
    ranked,
    table,
    time_series,
    titled,
    whole,
    year_end,
    year_label,
)
from export.config import FUND_BARS, TRANSIT

RIDERSHIP = "transport.ttc_ridership"
RETURN = "transport.municipal_transit"
CITY_RETURN = "legislatures.fir_toronto"
COMMUNITY_FUND = "transport.community_building_fund"
TRANSIT_FUND = "transport.public_transit_fund"
CITY, CITY_NAME = "toronto", "Toronto"
PROVINCE = "Ontario"


def ttc_long_run(db):
    """The TTC's trips since 1985, from two sources that agree in the years both have."""
    if not db.has("raw.ontario_municipal_transit"):
        return None
    rows = db.rows("transport_ttc_long_run", {"municipality_id": TRANSIT[CITY]})
    own = [row["year"] for row in rows if row["source"] == RIDERSHIP]
    if not own:
        return None
    block = time_series(
        [("trips", "Trips", CITY, {date(row["year"], 1, 1): row["trips"] for row in rows})],
        "year",
        "count",
        [
            db.ref(RIDERSHIP, year_end(date(max(own), 1, 1)), money=False),
            db.ref(
                RETURN,
                year_end(date(rows[-1]["year"], 1, 1)),
                extra=f"Used here from {max(own) + 1}.",
                money=False,
            ),
        ],
    )
    return titled(block, say.trips_long_run(block))


# --- The Canada Community-Building Fund -----------------------------------------------------------


def city_fund(db):
    """What the fund sets aside for Toronto, beside what the City counted as income from it.

    It ends where the City's returns do. The newest amount set aside is in fund_cities().
    """
    if not db.has("raw.community_building_fund") or not db.has("raw.fir_municipalities"):
        return None
    rows = db.rows("transport_city_fund", {"place": CITY_NAME})
    last = max((row["year"] for row in rows if row["counted"] is not None), default=None)
    if last is None:
        return None
    rows = [row for row in rows if row["year"] <= last]
    repeated = [
        f"{before['year']} and {row['year']}"
        for before, row in pairwise(rows)
        if row["counted"] and row["counted"] == before["counted"] and row["set_aside"] != before["set_aside"]
    ]
    block = time_series(
        [
            (
                "counted",
                "The City’s income from it",
                CITY,
                {date(row["year"], 1, 1): row["counted"] for row in rows if row["counted"] is not None},
            ),
            (
                "set_aside",
                "Set aside by Ottawa",
                CITY,
                {date(row["year"], 4, 1): row["set_aside"] for row in rows},
            ),
        ],
        "year",
        "cad",
        [
            db.ref(COMMUNITY_FUND, year_end(date(last, 4, 1))),
            db.ref(
                CITY_RETURN,
                caveat="The line of the return for this fund, by calendar year."
                + (
                    f" The returns for {' and for '.join(repeated)} give the same amount, although what was set aside changed."
                    if repeated
                    else ""
                ),
                basis="city_revenue",
            ),
        ],
    )
    return titled(block, say.city_fund(block))


def fund_rows(db):
    """Use db.once(...)."""
    return db.rows("transport_community_fund") if db.has("raw.community_building_fund") else []


def fund_year(rows):
    return date(int(rows[0]["fiscal_year"][:4]), 4, 1)


def plain_name(published):
    """'Peel, Regional Municipality of' -> 'Peel, Regional Municipality'; 'Toronto, City of' -> 'Toronto'."""
    return published.removesuffix(", City of").removesuffix(" of")


def fund_cities(db):
    """The municipalities of Ontario with most set aside in the newest year."""
    rows = [row for row in db.once(fund_rows) if row["province"] == PROVINCE and row["amount"]]
    if not rows:
        return None
    total = sum(row["amount"] for row in rows)
    period = year_label(fund_year(rows))
    block = ranked(
        [
            bar(
                plain_name(row["recipient"]),
                cad(row["amount"]),
                CITY if row["recipient"].startswith(CITY_NAME) else None,
            )
            for row in rows[:FUND_BARS]
        ],
        "cad",
        period,
        [
            db.ref(
                COMMUNITY_FUND,
                extra=f"{len(rows):,} recipients in Ontario; the largest are shown. A region and the towns in it each get a part of their own.",
            )
        ],
    )
    block["wholes"] = [whole(total, period)]
    return titled(block, say.fund_cities(block, total))


def fund_list(db):
    """Every recipient in Canada, for a file of its own."""
    rows = db.once(fund_rows)
    return table(
        [
            {
                "recipient": row["recipient"],
                "kind": row["recipient_type"],
                "province": row["province"],
                "fiscal_year": year_label(fund_year(rows)),
                "amount": cad(row["amount"]),
                "prior_amount": cad(row["prior_amount"]),
                "all_years": cad(row["all_years"]),
                "since": row["first_year"],
            }
            for row in rows
        ],
        [db.ref(COMMUNITY_FUND)] if rows else [],
    )


# --- The Canada Public Transit Fund ----------------------------------------------------------------


def transit_fund_rows(db):
    return db.rows("transport_public_transit_fund") if db.has("raw.public_transit_fund") else []


def transit_fund(db):
    rows = transit_fund_rows(db)
    if not rows:
        return None
    total = sum(row["amount"] for row in rows)
    block = ranked(
        [
            bar(
                row["recipient"],
                cad(row["amount"]),
                CITY if row["recipient"].startswith(CITY_NAME) else None,
                row["province"],
            )
            for row in rows[:FUND_BARS]
        ],
        "cad",
        "Ten years",
        [
            db.ref(
                TRANSIT_FUND,
                rows[0]["published"],
                extra=f"{len(rows)} transit services; the largest are shown.",
            )
        ],
    )
    block["wholes"] = [whole(total, "Ten years")]
    return titled(block, say.transit_fund(block, total))


def transit_fund_list(db):
    rows = transit_fund_rows(db)
    return table(
        [
            {"recipient": row["recipient"], "province": row["province"], "amount": cad(row["amount"])}
            for row in rows
        ],
        [db.ref(TRANSIT_FUND, rows[0]["published"])] if rows else [],
    )


# --- For the page ----------------------------------------------------------------------------------


def fund_blocks(db):
    return {
        "ttc_long_run": ttc_long_run(db),
        "city_fund": city_fund(db),
        "fund_cities": fund_cities(db),
        "transit_fund": transit_fund(db),
        "transit_fund_list": transit_fund_list(db),
        "record_lists": {"community_building_fund": len(db.once(fund_rows)) or None},
    }


def transport_lists(db):
    """The files of the folder transportation/."""
    listed = fund_list(db)
    return {"community_building_fund": listed} if listed else {}


def fund_notes(db):
    if not db.once(fund_rows):
        return []
    return [
        note(
            "The same money is in the City’s books",
            "The City counts this money as income in the year it uses it, so the two lines are one sum seen from both ends: never add them. One can "
            "run ahead of the other, as when Ottawa pays a one-time addition and the City uses it later.",
            "city_fund",
        ),
        note(
            "Not only for transit",
            "Cities may spend the Community-Building Fund on transit, roads, water, waste and more. The list does not say what each one chose. The Public "
            "Transit Fund is for transit alone.",
            "fund_cities",
        ),
    ]
