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
        ways=("federal_costs", "purpose", "federal_departments", "federal_programs", "audited_accounts"),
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
        ways=("ontario_accounts", "purpose", "ontario_monitor", "audited_accounts"),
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
    # Only this government's figures changed, in a source that covers several.
    level: str | None = None
    # Only these lines of a published statement changed, as the loader names them (core.finances item).
    items: tuple[str, ...] | None = None
    # The official page that says so, as (name, address), where it is not the source of the figures.
    source: tuple[str, str] | None = None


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
    # As the footnotes of the publisher's tables put it.
    "government_finances.reference_tables": (
        Break(
            date(1983, 4, 1),
            "New accounting",
            "From 1983–84 the federal accounts count money when it is earned or owed, not when it is paid, so earlier years do not compare.",
            level="federal",
        ),
        Break(
            date(1993, 4, 1),
            "New accounting",
            "From 1993–94 Ontario's accounts follow the national standards for public sector accounting, so earlier years do not compare.",
            level="ontario",
        ),
        Break(
            date(2001, 4, 1),
            "Pensions recounted",
            "From 2001–02 Ontario's spending and net debt reflect another way of counting the assets of shared pension plans.",
            level="ontario",
            items=("Total expenditures", "Net debt"),
        ),
        Break(
            date(2005, 4, 1),
            "Hospitals, schools added",
            "From 2005–06 Ontario's accounts take in hospitals, school boards and colleges.",
            level="ontario",
        ),
        Break(
            date(2016, 4, 1),
            "Investment income moved",
            "From 2016–17 Ontario counts its investment income as revenue. Before, it was taken off the interest paid.",
            level="ontario",
            items=("Debt charges", "Total revenues", "Total expenditures"),
        ),
    ),
    "federal_finances.debt_charges": (
        Break(
            date(2017, 4, 1),
            "Pension interest recounted",
            "From 2017–18 interest on pensions is worked out with another rate. The years before are as first published, so their totals are higher "
            "than in the yearly accounts, which were corrected later.",
        ),
    ),
    "ontario_finances.annual_report": (
        Break(
            date(2021, 4, 1),
            "Investment income moved",
            "From 2021–22 these reports count investment income as revenue. Before, it was taken off the interest paid.",
            items=("Interest and Investment Income",),
        ),
    ),
    # The law on who may give changed, and with it what is reported.
    "donations.elections_canada": (
        Break(
            date(2004, 1, 1),
            "Business gifts limited",
            "From 2004 businesses and unions could give nothing to a party and only a small amount to its candidates and riding associations, "
            "gifts by one person were limited, and riding associations and nomination contestants began to report.",
            source=(
                "Library of Parliament, legislative summary of Bill C-24",
                "https://publications.gc.ca/Collection-R/LoPBdP/LS/372/372c24-e.htm",
            ),
        ),
        Break(
            date(2007, 1, 1),
            "Individuals only",
            "From 2007 only individuals may give, to anyone, and they may give less than before.",
            source=(
                "Government of Canada, fact sheet on the Federal Accountability Act",
                "https://bac-lac.wayback.archive-it.org/web/20071115004120/http:/www.faa-lfi.gc.ca/fs-fi/16/01fs-fi_e.asp",
            ),
        ),
        Break(
            date(2015, 1, 1),
            "Party allowance ended",
            "The public allowance parties got for each of their votes was cut in steps from April 2012. The last one covered January to March "
            "2015, so parties depend more on contributions since.",
            source=(
                "Parliament of Canada, Bill C-13 of 2011, section 181",
                "https://www.parl.ca/documentviewer/en/41-1/bill/C-13/royal-assent/page-209",
            ),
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


@dataclass(frozen=True)
class PeriodNote:
    """What was particular about some years of a source. It explains them and cuts no line: a Break does that."""

    first: date  # first day of the first year it is about
    last: date  # the same of the last one
    label: str
    text: str  # sentences; {placeholders} are worked out from the data by export/facts.py
    source: tuple[str, str]  # the official page that says so, as (name, address)
    # Only this government's figures, in a source that covers several.
    level: str | None = None


# Printed beside a chart of the source, and under a signal that those years raised.
PERIOD_NOTES = {
    "ontario_finances.school_board_finances": (
        PeriodNote(
            date(2023, 9, 1),
            date(2023, 9, 1),
            "Back pay in 2023–24",
            "In this school year boards paid their staff raises going back to September 2019. That settled the dispute over the law that had "
            "capped raises (Bill 124), after the boards had made their plans, and the Province gave them the money for it. {boards_2023}",
            (
                "Ontario Ministry of Education, memorandum 2024: B02, Monetary Resolution to Bill 124",
                "https://efis.fma.csc.gov.on.ca/faab/Enrolment/2023-2024/B02_EN.pdf",
            ),
        ),
    ),
    "government_finances.reference_tables": (
        PeriodNote(
            date(2008, 4, 1),
            date(2016, 4, 1),
            "Accounts corrected later",
            "The final accounts for 2008–09 to 2016–17 were corrected in 2018 for another way of working out what pensions cost. So in those years part "
            "of the change is that correction, not what was added after March.",
            (
                "Department of Finance Canada, Annual Financial Report 2025–26, note to chart 1",
                "https://www.canada.ca/en/department-finance/services/publications/annual-financial-report/2026.html",
            ),
            level="federal",
        ),
    ),
}


@dataclass(frozen=True)
class BalanceGap:
    """Two counts of what one government took in and spent, and why they differ."""

    other: str  # the way of counting set against the final accounts: a key of BASES
    why: str  # the results (revenue less spending) differ
    why_spending: str  # the spending totals differ
    source: tuple[str, str]


# The whole government's result in its audited accounts, for every government that has them.
FINAL_ACCOUNTS = "audited_accounts"
BALANCE_GAPS = {
    "federal": BalanceGap(
        "federal_costs",
        "The monthly accounts to March are not final. More is recorded once the year is over: tax found owing when returns are assessed, and new "
        "values for claims and other things the government owes or owns. The finance ministry says so in the March issue, and that the "
        "deficit can grow or shrink by it.",
        "The monthly accounts to March are not final. Costs recorded once the year is over, such as new values for claims and other things the "
        "government owes or owns, are only in the final accounts. The finance ministry says so in the March issue.",
        (
            "Department of Finance Canada, The Fiscal Monitor, March 2026",
            "https://www.canada.ca/en/department-finance/services/publications/fiscal-monitor/2026/03.html",
        ),
    ),
    "ontario": BalanceGap(
        "ontario_accounts",
        "The ministries' statements cover the ministries alone. They leave out what hospitals, school boards and colleges take in themselves, "
        "and part of what the Province's businesses and agencies bring in, while the grants to those bodies are in. So revenue less spending in them "
        "is not Ontario's deficit.",
        "The ministries' statements cover the ministries alone. The grants to hospitals, school boards and colleges are in, but not what those "
        "bodies spend out of money they take in themselves.",
        (
            "Government of Ontario, Public Accounts 2025–26: Ministry Statements and Schedules",
            "https://www.ontario.ca/page/public-accounts-2025-26-ministry-statements-and-schedules",
        ),
    ),
}
# Kinds of revenue as Ontario's two sets of accounts name them: (name on the site, pattern), the first that fits.
REVENUE_KINDS = (
    ("Taxes", r"^taxation"),
    ("Federal transfers", r"government of canada"),
    ("Government businesses", r"government (business )?enterprises"),
    ("Hospitals’, schools’ and colleges’ own income", r"broader public sector"),
    ("Fees, interest and other revenue", r""),
)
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
# Tables whose years are calendar years for every government.
CALENDAR_YEARS = {
    "core.donations",
    "core.ethics_disclosures",
    "core.lobbying_registrations",
    "core.lobbying_communications",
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
    "toronto.section_37": ("raw.toronto_section_37", "year(decision_date)", "decision_date IS NOT NULL"),
    "reference.cofog_consolidated": ("raw.cofog", "ref_year", "table_id = '10-10-0005'"),
    "transport.transit_fares": ("raw.transit_monthly", "year(month)", "fare_revenue IS NOT NULL"),
    "transport.municipal_transit": ("raw.ontario_municipal_transit", "year", "true"),
    # Held until the publisher agrees, and until then in no table by this name (export/held.py).
    "transit_reports.ttc_operating_statistics": ("raw.ttc_operating_statistics", "year", "true"),
    "transport.community_building_fund": (
        "raw.community_building_fund",
        "left(fiscal_year, 4)",
        "amount IS NOT NULL",
    ),
    "health.institutions": ("raw.statcan_health_institutions", "ref_year", "true"),
    "health.residential_care": ("raw.statcan_residential_care", "ref_year", "true"),
    "health.ambulance_response": ("raw.ontario_ambulance_response", "year", "actual_share IS NOT NULL"),
    "health.major_transfers": ("raw.federal_major_transfers", "left(fiscal_year, 4)", "NOT is_plan"),
    # "2026-1" is April to June 2025, and "2026-4" January to March 2026.
    "parliament.commons_expense_details": (
        "raw.commons_expense_details",
        "(left(quarter, 4)::INTEGER - (right(quarter, 1) <> '4')::INTEGER)",
        "true",
    ),
    "legislatures.senate_expense_details": ("raw.senate_expense_details", "left(quarter, 4)", "true"),
    "legislatures.senate_contracts": ("raw.senate_contracts", "year(period_start)", "true"),
    "reports.auditor_reports": ("raw.auditor_reports", "year(published)", "published IS NOT NULL"),
    "public_accounts.transfers_by_province": (
        "raw.federal_transfers_by_province",
        "left(fiscal_year, 4)",
        "true",
    ),
}
# Raw sources that are one list, dated by the day it was published: {source: (table, day column)}.
RAW_LISTS = {
    "wait_times.emergency": ("raw.ontario_emergency_waits", "month"),  # held too
    "transport.highway_programs": ("raw.ontario_highway_program", "published"),
    "transport.public_transit_fund": ("raw.public_transit_fund", "published"),
}

# --- Names that are not there ---


@dataclass(frozen=True)
class NameKind:
    """What the site says where a vendor, recipient or payee has no name, by the reason."""

    label: str  # in place of one name, and over the bar of all of them
    plural: str  # over the money of a list that names the others
    in_words: str  # after "12 contracts, worth $3 million," in a caution; {noun} is "vendor"


# The kinds are those of ingest/names.py, which decides which of them a published word is.
NAME_KINDS = {
    "withheld": NameKind(
        "Name withheld by the publisher",
        "Names withheld by the publisher",
        "with the {noun}'s name withheld by the publisher",
    ),
    "blank": NameKind("Not filled in", "Names not filled in", "with the {noun}'s name not filled in"),
    "category": NameKind(
        "Individuals, groups or suppliers, not named",
        "Individuals, groups or suppliers, not named",
        "with only a kind of {noun} given",
    ),
    "many": NameKind(
        "Many recipients in one entry",
        "Many recipients in one entry",
        "that each add up what many {noun}s got in one entry",
    ),
}

# --- Contracts and grants ---
# Departments with a colour of their own in the chart of batch reports; the others are one.
BATCH_LINES = 3
# What the Treasury Board lets departments report together, as (name, address).
BATCH_RULES = (
    "Treasury Board of Canada Secretariat, Guidelines on the Reporting of Grants and Contributions Awards, Appendix C",
    "https://www.tbs-sct.canada.ca/pol/doc-eng.aspx?id=32563",
)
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
# Grants and contracts from this much that share their organization, name, day and amount with another
# are marked as possibly listed twice (queries/setup_possible_duplicates.sql). They stay in every total.
# Below it, equal amounts on one day are mostly programs that pay everyone the same.
DUPLICATE_MIN_VALUE = 1_000_000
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

# --- Transit ---
# The municipality of raw.ontario_municipal_transit whose transit a government runs, and how its
# transit commission is named in the City's budgets and on Ontario's salary list (SQL patterns).
TRANSIT = {"toronto": "20002"}
TTC_BUDGET = "Toronto Transit Commission%"
TTC_EMPLOYER = r"toronto transit comm|- TTC$"
# Services carrying fewer trips a year are not compared: a few buses in a small town cost far more a trip.
MIN_TRIPS = 1_000_000
# Cities drawn for each federal fund: the largest.
FUND_BARS = 15
# Highway contracts from this much are called large in the sentence above their chart.
LARGE_HIGHWAY = 100e6

# --- Whole governments' finances ---
# What each government's lines are called in Finance Canada's tables.
ACCOUNT_LINES = {
    "federal": {
        "debt": "Net debt",
        "interest": "Public debt charges",
        "revenue": "Total revenues",
        "spending": "Total expenses",
    },
    "ontario": {
        "debt": "Net debt",
        "interest": "Debt charges",
        "revenue": "Total revenues",
        "spending": "Total expenditures",
    },
}
# Bars and lines drawn for a list too long to draw, such as tax measures or Crown corporations: its largest.
LARGEST_BARS, LARGEST_LINES = 10, 6
# A council term, or a member in it, needs this many sessions before a share of them is worked out.
MIN_SESSIONS = 20

# --- Money in politics ---
# A figure resting on fewer contributions than this is not shown: it could show what one person gave.
FEWEST_CONTRIBUTIONS = 5
# Parties with a line of their own, and with a bar of their own; the others are one.
PARTY_LINES, PARTY_BARS = 7, 10
# A party is in the chart of gift sizes if it got at least this share of what all parties got.
MIN_PARTY_SHARE = 0.01
RIDING_BARS = 20
# The newest election whose contributions the City of Toronto publishes, and the offices as it writes them:
# (key, name on the site, pattern). The four school boards are one, as three of them have few contributions.
CITY_ELECTION = 2018
CITY_OFFICES = (
    ("mayor", "Mayor", r"^Mayor$"),
    ("councillor", "City councillor", r"^Councillor$"),
    ("trustee", "School trustee", r"^(Toronto .*School Board|Conseil scolaire)"),
)
# Contacts that lobbyists report in Toronto: the first year whose contacts all have a date.
CONTACTS_FROM = 2012
CONTACT_BARS = 15
# Subjects of Toronto's registry that it splits finely: (name on the site, pattern). Others stay as published.
SUBJECT_GROUPS = (
    ("Planning and development", r"^(planning and development|zoning|combined application)"),
    ("Roads, bridges, cycling and Metrolinx", r"^transportation"),
)
# As the finance ministry names it in its list of tax measures.
POLITICAL_TAX_CREDIT = "Political Contribution Tax Credit"

# --- What members' offices buy ---
# (key, words, kinds of report, pattern of the published purpose). The first that fits is taken; purposes
# are worded in hundreds of ways that change over the years.
PURCHASES = (
    (
        "ottawa_travel",
        "Travel to Ottawa and lodging there",
        ("travel",),
        r"to/from constituency and ottawa|session or related activities in ottawa|secondary residence|senate sitting",
    ),
    ("other_travel", "Other travel", ("travel",), r""),
    ("hospitality", "Hospitality", ("hospitality",), r""),
    (
        "technology",
        "Phones, internet and computers",
        ("contract",),
        r"voice|phone|internet|cable|computer|software|licen[cs]e renewal|telecommunication|video comm|long distance|toll-free|"
        r"data (plan|comm)|digital comm|it support|information technology|photocopier|equipment rental|office equipment|securid",
    ),
    (
        "advertising",
        "Advertising, printing and mail",
        ("contract",),
        r"advertis|print|householder|mail|postage|courier|freight|signage|promotional|photograph|web ?site|bulk paper|pins and flags",
    ),
    (
        "contractors",
        "Contracted staff and advice",
        ("contract",),
        r"officer|expert|consultant|communication services|writer|office (assistant|support)|translation|legal|temporary|human resources|"
        r"captioning|accounting|professional services",
    ),
    (
        "office_space",
        "Office space",
        ("contract",),
        r"rental|rent and|lease|utilit|janitorial|renovation|insurance|reconfiguration|alarm|security|common area|relocation|tenant|storage",
    ),
    ("other_goods", "Supplies, furniture, training and other", ("contract",), r""),
)
# Lines kept for one member, and in the list of the largest of all MPs.
MEMBER_LINES, LARGEST_PURCHASES = 25, 500

# --- Ethics registry ---
# Roles of cabinet members, as the registry writes them.
CABINET_ROLES = (
    r"^(member of parliament|(deputy )?prime minister|minister|secretary of state|parliamentary secretary|"
    r"president of the (treasury|k\.?p\.?c|king|queen))"
)
# (key, words, pattern of the role), the first that fits.
OFFICES = (
    ("cabinet", "Prime ministers, ministers and parliamentary secretaries", CABINET_ROLES),
    (
        "staff",
        "Ministers’ staff",
        r"advis[oe]r|assistant|driver|^advance|press secretary|chief of staff|director of (communications|issues|parliamentary|tour|policy)",
    ),
    (
        "executives",
        "Deputy ministers, heads of agencies and envoys",
        r"deputy minister|chief executive|^president|ambassador|consul|special representative|comptroller",
    ),
    ("boards", "Members of boards, tribunals and commissions", r"member|commissioner|director|chair"),
    ("other", "Other office-holders", r""),
)

# --- People ---
# Votes with the most dissent kept per Parliament.
DISSENT_ROWS = 10
# Everyday and narrow names of parties. A party not listed keeps its published name.
PARTY_NAMES = {
    "Animal Protection Party of Canada": ("Animal Protection", "Animal"),
    "Bloc Québécois": ("Bloc Québécois", "Bloc"),
    "Canadian Future Party": ("Canadian Future", "Future"),
    # The Reform Party took this name in 2000: one party, so one line.
    "Canadian Reform Conservative Alliance": ("Reform and Canadian Alliance", "Alliance"),
    "Christian Heritage Party": ("Christian Heritage", "CHP"),
    "Christian Heritage Party of Canada": ("Christian Heritage", "CHP"),
    "Conservative": ("Conservative", "Cons."),
    "Conservative Party of Canada": ("Conservative", "Cons."),
    "Green Party": ("Green", "Green"),
    "The Green Party of Canada": ("Green", "Green"),
    "Green Party of Canada": ("Green", "Green"),
    "Green Party of Ontario": ("Green", "Green"),
    "Liberal Party": ("Liberal", "Liberal"),
    "Liberal Party of Canada": ("Liberal", "Liberal"),
    "New Democratic Party": ("NDP", "NDP"),
    "New Democratic Party of Ontario": ("NDP", "NDP"),
    "Ontario Liberal Party": ("Liberal", "Liberal"),
    "People's Party of Canada": ("People’s", "PPC"),
    "Progressive Conservative Party": ("Progressive Conservative", "PC"),
    "Progressive Conservative Party of Canada": ("Progressive Conservative", "PC"),
    "Progressive Conservative Party of Ontario": ("Progressive Conservative", "PC"),
    "Reform Party": ("Reform and Canadian Alliance", "Alliance"),
    "Reform Party of Canada": ("Reform and Canadian Alliance", "Alliance"),
}

# --- Summaries ---
# Programs, organizations and records named under each signal in the Markdown summary.
NAMED_ITEMS = 10

# A page's summary longer than this, in bytes, is split: a file for each section, and a short one that lists them.
SUMMARY_LIMIT = 40_000
# llms-full.txt gives each page's findings and where to read on, never the items of a list, so it grows only with
# the number of sections. A test fails above this many bytes.
OVERVIEW_LIMIT = 120_000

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
    # Transit, against the service's own past. The margin is the fall in the share of running costs paid by
    # fares that only 1 in 20 yearly changes reached before the pandemic: the 5th percentile of the 243 changes
    # from one year to the next, 2009 to 2019, in the 25 Ontario services with MIN_TRIPS trips or more
    # (-4.3 points; 2014 to 2019 alone gives -3.9). Measured on 2026-12-25 with queries/transit_fare_changes.sql, which
    # also counts on the site how many changes were that large.
    "fare_share_fall": 0.043,
    # Transit, against its peers: the cost beyond fares of each trip is in the highest quarter of those
    # services in the year.
    "peer_quantile": 0.75,
    # Whole governments' finances, accepted by the owner on 2026-12-25 (DESIGN.md, section 8).
    "board_over": 0.05,  # a school board's spending above its plan,
    "board_years": 3,  # in this many
    "board_window": 6,  # of the newest school years
    "min_loss": 10e6,  # a Crown corporation's net loss, after money from the government,
    "loss_years": 3,  # in this many
    "loss_window": 5,  # of the newest years
    "given_up_times": 2,  # debts written off, forgiven or waived, against the organization's usual year,
    "min_given_up": 50e6,  # and in all
    "min_other_years": 5,  # that make up a usual year
    "rising_years": 3,  # interest taking a larger share of revenue, in a row
}
# The years before the pandemic whose average a transit service is held against.
FARE_BASE_YEARS = (2015, 2019)
