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
    # Every way its whole spending is counted, as keys of export/sources.py BASES. The first is
    # the one behind the headline total; the others are set beside it where a page uses them.
    ways: tuple[str, ...]
    # The way that sorts all of it by purpose, for sector charts and comparisons.
    sectors_by: str
    # Finest published grain, for the spending line. Budgets where no actuals exist.
    timeline_source: str
    # Preferred sources for organizations and for programs. Sources repeat each other's
    # dollars, so exactly one is used at a time.
    organization_source: str
    program_source: str
    # Yearly accounts that also give revenue, when no finer source does: a key of BASES.
    accounts: str | None
    # Statistics Canada's names for the place whose prices and population apply.
    price_place: str
    people_place: str
    # First day of the fiscal year is the first of this month.
    first_month: int
    # Plural noun for the rows of the budget chart.
    bodies: str
    # What its votes on money are grouped by. A city council's belong to a council term.
    votes_by: str = "fiscal_year"  # or "session"
    # Who votes, and the source of each member's ballots.
    chamber: str = ""
    ballots_source: str = ""


GOVERNMENTS = {
    "federal": Government(
        label="Federal",
        name="Federal",
        mid_name="federal",
        spender="Ottawa",
        ways=("federal_costs", "purpose", "federal_departments", "federal_programs"),
        sectors_by="purpose",
        timeline_source="federal.fiscal_monitor",
        organization_source="federal.infobase_org",
        program_source="federal.infobase_program",
        accounts=None,
        price_place="Canada",
        people_place="Canada",
        first_month=4,
        bodies="departments",
        chamber="House of Commons",
        ballots_source="parliament.ballots",
    ),
    "ontario": Government(
        label="Ontario",
        name="Ontario",
        mid_name="Ontario",
        spender="Ontario",
        # Audited and counted one way throughout; the quarterly figures have a break in 2024.
        ways=("ontario_accounts", "purpose", "ontario_monitor"),
        sectors_by="purpose",
        timeline_source="ontario.fao_spending",
        organization_source="ontario.fao_spending",
        program_source="ontario.fao_spending",
        accounts="ontario_accounts",
        price_place="Ontario",
        people_place="Ontario",
        first_month=4,
        bodies="ministries",
        chamber="Legislative Assembly",
        ballots_source="legislatures.ola_votes",
    ),
    "toronto": Government(
        label="Toronto",
        name="City of Toronto",
        mid_name="City of Toronto",
        spender="Toronto",
        # Without depreciation everywhere but in the filed accounts, so that every total, share and
        # change is the same on each page and counted as for the other two governments' sectors.
        ways=("city_spending", "city_accounts", "city_budget"),
        sectors_by="city_spending",
        timeline_source="toronto.operating_budget",
        organization_source="toronto.operating_budget",
        program_source="toronto.operating_budget",
        accounts="city_accounts",
        # The metropolitan area is the smallest place priced; population is the City's own.
        price_place="Toronto",
        people_place="Toronto (city)",
        first_month=1,
        bodies="police commands",  # the only part with budgets beside recent actuals
        votes_by="session",
        chamber="City Council",
        ballots_source="toronto.council_votes",
    ),
}
LEVELS = tuple(GOVERNMENTS)
LEVEL_LABEL = {level: government.label for level, government in GOVERNMENTS.items()}

HOUSING = "Social services and housing"


@dataclass(frozen=True)
class Break:
    """A day on which a source changed what it counts."""

    day: date
    label: str  # short, for the chart
    text: str  # a sentence, printed below the chart
    # Only these sectors changed. Totals changed with them; other sectors are not cut.
    sectors: tuple[str, ...] | None = None


SMALL_PAYMENTS_ADDED = (
    Break(
        date(2009, 4, 1),
        "Small payments added",
        "Until 2008–09 only payments of $100,000 or more are listed. Totals for those years leave out everything smaller, "
        "so they are too low and cannot be compared with later ones.",
    ),
)

# Every chart drawn from the source stops its line there, and no change is worked out across it.
BREAKS = {
    "public_accounts.transfer_payments": SMALL_PAYMENTS_ADDED,
    "public_accounts.professional_services": SMALL_PAYMENTS_ADDED,
    "ontario.fao_spending": (
        Break(
            date(2024, 4, 1),
            "Count widened",
            "From 2024–25 the figures take in hospitals, school boards, colleges and agencies. Most of the jump that year is this "
            "change, not new spending.",
        ),
    ),
    "toronto.operating_budget": (
        Break(
            date(2022, 1, 1),
            "Water reserves left out",
            "From 2022 the files leave out most of what Toronto Water puts into its reserves, about $1.0–1.2 billion a year, so later "
            "budgets look smaller than they are.",
        ),
    ),
    "legislatures.fir_toronto": (
        Break(
            date(2013, 1, 1),
            "Housing counted differently",
            "From 2013 the City's return takes a large transfer off the cost of public housing each year.",
            (HOUSING,),
        ),
        Break(
            date(2023, 1, 1),
            "Housing counted differently",
            "From 2023 the return no longer takes that transfer off, so public housing looks much larger than in the years before.",
            (HOUSING,),
        ),
    ),
    "legislatures.politician_pay_history": (
        Break(
            date(2001, 1, 1),
            "Tax-free allowance ended",
            "Until 2000 members also got a tax-free allowance. It was folded into base pay in 2001, so that jump overstates the change.",
        ),
    ),
}
# Records before this day are known to be incomplete.
INCOMPLETE_BEFORE = {
    "federal.grants": date(2018, 4, 1),
    "public_accounts.transfer_payments": date(2009, 4, 1),
    "public_accounts.professional_services": date(2009, 4, 1),
}

# The day a record is dated, by table. A record dated after the data was loaded is a typing error
# at the source or something agreed ahead: it never moves a "data through" date or a newest year.
RECORD_DAYS = {
    "core.contracts": "contract_date",
    "core.grants": "agreement_date",
    "core.payments": "period_end",
    "core.expenses": "period_end",
    "core.bills": "latest_date",
    "core.votes": "vote_date",
    "core.donations": "coalesce(donation_date, period_end)",
    "core.lobbying_registrations": "changed_date",
    "core.lobbying_communications": "contact_date",
    "core.ethics_disclosures": "disclosed_date",
    "core.attendance": "session_date",
}
# Sources that fill no core table, because their rows are totals: {source: (table, year column, rows)}.
# A year that is not over is not counted as covered.
RAW_SOURCES = {
    "federal.small_contracts": ("raw.federal_small_contracts", "year", "year IS NOT NULL"),
    "ontario.cihi_health": ("raw.cihi_ontario_health_spending", "year", "NOT is_forecast"),
    "canadabuys.contract_history": (
        "raw.canadabuys_contract_history",
        "year(contract_award_date)",
        "contract_award_date IS NOT NULL",
    ),
    "canadabuys.award_notices": (
        "raw.canadabuys_award_notices",
        "year(publication_date)",
        "publication_date IS NOT NULL",
    ),
    "toronto.fir_return": ("raw.toronto_fir_return", "year", "true"),
    "reference.cofog_consolidated": ("raw.cofog", "ref_year", "table_id = '10-10-0005'"),
    "transport.transit_fares": ("raw.transit_monthly", "year(month)", "fare_revenue IS NOT NULL"),
    "transport.municipal_transit": ("raw.ontario_municipal_transit", "year", "true"),
    "transport.highway_programs": ("raw.ontario_highway_program", "year(published)", "true"),
    "health.institutions": ("raw.statcan_health_institutions", "ref_year", "true"),
    "health.residential_care": ("raw.statcan_residential_care", "ref_year", "true"),
    "health.major_transfers": ("raw.federal_major_transfers", "left(fiscal_year, 4)", "NOT is_plan"),
    "public_accounts.transfers_by_province": (
        "raw.federal_transfers_by_province",
        "left(fiscal_year, 4)",
        "true",
    ),
}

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
# Departments disclose each contract above this. The central buying department's own list also holds
# smaller ones, but few of them in later years, so its figures start here too.
DISCLOSED_ABOVE = 10_000
# Upper edges of the contract size bands; the last band is open.
SIZE_BANDS = (25e3, 100e3, 1e6, 10e6, 100e6)

# --- Staff ---
# The type of spending that pays an organization's own people.
STAFF_COST_TYPE = "Personnel"
# Every year's cost for each full-time equivalent is shown. The site names the years with fewer staff
# than this, and those above this many times the year's middle organization, and says why.
STAFF_FEW, STAFF_COST_HIGH = 10, 2

# --- Plans ---
# A gap from the plan is given as a share only of a plan this large. Ontario votes $1,000 as a
# placeholder for money it cannot foresee, and a share of that says nothing.
MIN_PLAN = 100_000

# --- Results, projects and pay ---
# Targets with an outcome a department needs before its share is shown.
MIN_TARGETS = 10
TOP_PROJECTS = 20
# Projects kept for each government's list, and points kept for the map over all governments.
PROJECT_ROWS, MAP_POINTS = 5_000, 6_000
PAY_BAND, PAY_TOP_CODE = 10_000, 300_000

# Years whose emergency programs could not be planned, by the calendar year each one starts
# in. Signals in them are marked on the site, never left out of the files.
PANDEMIC_YEARS = ("the pandemic years", (2020, 2021))

# --- People ---
# Votes with the most dissent kept per Parliament.
DISSENT_ROWS = 10
# Everyday and narrow names of parties. A party not listed keeps its published name.
PARTY_NAMES = {
    "Bloc Québécois": ("Bloc Québécois", "Bloc"),
    "Conservative": ("Conservative", "Cons."),
    "Conservative Party of Canada": ("Conservative", "Cons."),
    "Green Party": ("Green", "Green"),
    "Green Party of Canada": ("Green", "Green"),
    "Green Party of Ontario": ("Green", "Green"),
    "Liberal Party of Canada": ("Liberal", "Liberal"),
    "New Democratic Party": ("NDP", "NDP"),
    "New Democratic Party of Ontario": ("NDP", "NDP"),
    "Ontario Liberal Party": ("Liberal", "Liberal"),
    "Progressive Conservative Party of Ontario": ("Progressive Conservative", "PC"),
}

# --- Summaries ---
# Programs, organizations and records named under each signal in the Markdown summary.
NAMED_ITEMS = 10
# The same in llms-full.txt, which has a size limit: the first of these that fits is used.
NAMED_ITEMS_FULL = (NAMED_ITEMS, 5, 3, 1)

# --- Signals ---
# Chosen to give a readable number of results, not from any official standard. Shown on the site.
SIGNAL_RULES = {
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
