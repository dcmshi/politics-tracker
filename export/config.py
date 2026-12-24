"""What the export knows that the database does not say: the one place for constants.

Everything else (names, years, amounts) is read from the database. To add a government,
add it to GOVERNMENTS; to add a break in a source's figures, add it to BREAKS. See
"Extending the site" in web/README.md.
"""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Government:
    """How one government is named, and which source answers which question about it."""

    label: str
    name: str  # as in "City of Toronto spending per person rose ..."
    mid_name: str  # the same inside a sentence: "of federal spending"
    spender: str  # as in "Of every $100 Ottawa spends"
    # Yearly totals for the lead chart and the headline numbers.
    totals_source: str
    # Finest published grain, for the spending line. Budgets where no actuals exist.
    timeline_source: str
    # Preferred sources for organizations and for programs. Sources repeat each other's
    # dollars, so exactly one is used at a time.
    organization_source: str
    program_source: str
    # Audited or filed yearly accounts, when they are a different source from the above.
    accounts_source: str | None
    # Statistics Canada's names for the place whose prices and population apply.
    price_place: str
    people_place: str
    # First day of the fiscal year is the first of this month.
    first_month: int
    # Plural noun for the rows of the budget chart.
    bodies: str


GOVERNMENTS = {
    "federal": Government(
        label="Federal",
        name="Federal",
        mid_name="federal",
        spender="Ottawa",
        totals_source="federal.fiscal_monitor",
        timeline_source="federal.fiscal_monitor",
        organization_source="federal.infobase_org",
        program_source="federal.infobase_program",
        accounts_source=None,
        price_place="Canada",
        people_place="Canada",
        first_month=4,
        bodies="departments",
    ),
    "ontario": Government(
        label="Ontario",
        name="Ontario",
        mid_name="Ontario",
        spender="Ontario",
        # Audited and counted one way throughout; the quarterly figures have a break in 2024.
        totals_source="ontario.ministry_statements",
        timeline_source="ontario.fao_spending",
        organization_source="ontario.fao_spending",
        program_source="ontario.fao_spending",
        accounts_source="ontario.ministry_statements",
        price_place="Ontario",
        people_place="Ontario",
        first_month=4,
        bodies="ministries",
    ),
    "toronto": Government(
        label="Toronto",
        name="City of Toronto",
        mid_name="City of Toronto",
        spender="Toronto",
        totals_source="legislatures.fir_toronto",
        timeline_source="toronto.operating_budget",
        organization_source="toronto.operating_budget",
        program_source="toronto.operating_budget",
        accounts_source="legislatures.fir_toronto",
        # The metropolitan area is the smallest place priced; population is the City's own.
        price_place="Toronto",
        people_place="Toronto (city)",
        first_month=1,
        bodies="police commands",  # the only part with budgets beside recent actuals
    ),
}
LEVELS = tuple(GOVERNMENTS)
LEVEL_LABEL = {level: government.label for level, government in GOVERNMENTS.items()}

# Dates on which a source changed what it counts: {source: (day, short label)}. Every chart
# drawn from the source stops its line there, and no change is worked out across it.
BREAKS = {
    # Hospitals, school boards, colleges and agencies are included from 2024-25.
    "ontario.fao_spending": (date(2024, 4, 1), "Count widened"),
    # Most of Toronto Water's reserve contributions are missing from 2022.
    "toronto.operating_budget": (date(2022, 1, 1), "Water reserves left out"),
    # Public housing is net of rent and subsidies from 2013.
    "legislatures.fir_toronto": (date(2013, 1, 1), "Housing counted differently"),
    # Until 2000 members also got a tax-free allowance; it was folded into base pay.
    "legislatures.politician_pay_history": (date(2001, 1, 1), "Tax-free allowance ended"),
}
# Records before this day are known to be incomplete.
INCOMPLETE_BEFORE = {"federal.grants": date(2018, 4, 1)}

# --- Contracts and grants ---
CONTRACTS_FROM = date(2010, 4, 1)
# The City's list only became complete in 2012.
CITY_CONTRACTS_FROM = date(2012, 1, 1)
# The federal award method is mostly unknown before this fiscal year, so no share starts earlier.
METHOD_FROM = date(2017, 4, 1)
# Rankings cover this many complete years.
WINDOW = 5
# "Grew after award" lists: at least this much at award, and at least this increase.
MIN_ORIGINAL, MIN_INCREASE = 100_000, 1_000_000
# Upper edges of the contract size bands; the last band is open.
SIZE_BANDS = (25e3, 100e3, 1e6, 10e6, 100e6)

# --- Results, projects and pay ---
# Targets with an outcome a department needs before its share is shown.
MIN_TARGETS = 10
TOP_PROJECTS = 20
# Projects kept for each government's list, and points kept for the map over all governments.
PROJECT_ROWS, MAP_POINTS = 5_000, 6_000
PAY_BAND, PAY_TOP_CODE = 10_000, 300_000

# --- People ---
# Used only while core.governments, which names each mayor, is not loaded. Source: City
# Clerk's declarations of results for the 2023 by-election and the 2026 election.
MAYOR = "Olivia Chow"
# Votes with the most dissent kept per Parliament.
DISSENT_ROWS = 10
# Everyday and narrow names of parties. A party not listed keeps its published name.
PARTY_NAMES = {
    "Bloc Québécois": ("Bloc Québécois", "Bloc"),
    "Conservative": ("Conservative", "Cons."),
    "Green Party": ("Green", "Green"),
    "Green Party of Ontario": ("Green", "Green"),
    "New Democratic Party of Ontario": ("NDP", "NDP"),
    "Ontario Liberal Party": ("Liberal", "Liberal"),
    "Progressive Conservative Party of Ontario": ("Progressive Conservative", "PC"),
}

# --- Flags ---
# Chosen to give a readable number of flags, not from any official standard. Shown on the site.
FLAG_RULES = {
    "under": 0.25,
    "over": 0.25,
    "min_budget": 50e6,  # program spending against budget
    "lapsed_department": 0.2,
    "min_authority": 100e6,  # department money left unspent
    "sole_source": 0.5,
    "top3": 0.7,
    "consulting": 0.25,  # shares of contract value
    "min_contract_value": 50e6,
    "min_contracts": 50,  # size an organization needs to be tested
    "growth": 2.0,
    "min_growth_dollars": 10e6,  # value rose by 200% (tripled) and $10M
    "year_end": 0.2,
    "min_records": 50,
    "min_card_value": 250e3,  # share in the last month of the year
    "missed_targets": 0.5,
    "min_targets": MIN_TARGETS,
    "months_late": 12,  # past an infrastructure project's target date
}
