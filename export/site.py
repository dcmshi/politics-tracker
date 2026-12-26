"""What the export knows about the website: its address, its pages and what each one shows.

The machine-readable files (export/access.py) and the Markdown summaries (export/summaries.py)
are made from this list, so a page or section is described once. The site's name and addresses
are written in web/src/lib/config.ts and read from there.

Titles match the pages in web/src; tests/test_access.py fails when one is changed on only one side,
and when a page of the data has a section that is not listed here.
"""

import re
from dataclasses import dataclass
from functools import cache

from export.common import ROOT
from export.config import FARE_BASE_YEARS, LEVELS

CONFIG = ROOT / "web" / "src" / "lib" / "config.ts"


@cache
def setting(name):
    """A text constant of web/src/lib/config.ts."""
    found = re.search(rf"export const {name} =\s*'((?:[^'\\]|\\.)*)'", CONFIG.read_text(encoding="utf-8"))
    if not found:
        raise LookupError(f"No text constant {name} in {CONFIG}")
    return re.sub(r"\\(.)", r"\1", found[1])


@dataclass(frozen=True)
class Section:
    """One block of a page's data file, as a section of its summary.

    ``field`` is its place in the file, with a dot for a block inside a block. ``columns`` are
    (key, label, unit) for a block of plain rows; other shapes are recognized. ``newest`` keeps the first
    entry for each government, of a list that has one per Parliament. ``named_in`` is the field that
    holds what raises each signal, of which the first few are named. ``each`` is the key by whose values a long list
    is divided, a file for each, once the page's summary is split.
    """

    field: str
    title: str
    note: str = ""
    columns: tuple[tuple[str, str, str], ...] = ()
    newest: bool = False
    named_in: str = ""
    each: str = ""


@dataclass(frozen=True)
class Page:
    path: str  # on the site
    title: str
    about: str  # one line, for a list of links
    sections: tuple[Section, ...] = ()
    # Fields of the file that are lists of records: {field: what one list holds}. Too long for a summary.
    lists: tuple[tuple[str, str], ...] = ()
    # Pages about the rest of the same thing: keys of PAGES.
    see_also: tuple[str, ...] = ()


# Blocks that hold several sections, with a heading for all of them together.
GROUPS = {
    "debt": "Debt and interest",
    "uncollected": "Money not collected",
    "tax_measures": "What tax measures cost",
    "crown_corporations": "Crown corporations",
    "city_finances": "Property tax, debt, reserves and staff",
    "school_boards": "School boards",
    "mid_year_requests": "What was asked for during the year",
    "public_salaries": "Public salaries",
}


def government_page(level, title, about):
    return Page(
        f"/{level}/",
        title,
        about,
        (
            Section("annual_spending", "Actual spending per year"),
            Section("sector_share", "What the money is spent on"),
            Section("sector_spending", "Spending in each sector"),
            Section("provincial_health", "Health spending over the long run"),
            Section("organizations", "By organization"),
            Section("budget_vs_actual", "Budget and actual spending"),
            Section("spending_by_type", "What departments spend on"),
            Section(
                "results_by_year",
                "Targets departments set themselves",
                columns=(
                    ("fiscal_year", "Year", "text"),
                    ("met", "Met", "count"),
                    ("not_met", "Not met", "count"),
                    ("to_be_achieved", "To be achieved later", "count"),
                    ("not_available", "No result published", "count"),
                ),
            ),
            Section(
                "results_by_department",
                "Targets met by department",
                "Largest number of targets first: an order by size, not by result.",
                columns=(
                    ("organization", "Department", "text"),
                    ("met", "Met", "count"),
                    ("assessed", "With an outcome", "count"),
                    ("share_met", "Share met", "percent"),
                ),
            ),
            Section("spending_timeline", "Spending at the finest detail published"),
            Section("outlook", "The year under way, by ministry", "A forecast, not money spent."),
            Section("school_boards.total", "What school boards planned and spent"),
            Section("school_boards.funded", "Whether more money came in for it"),
            Section("school_boards.largest", "The largest school boards against their plans"),
            Section("social_assistance", "Cases on social assistance", "A number of cases, not of dollars."),
            Section("top_suppliers", "Largest suppliers"),
        ),
        (
            ("programs", "programs, with budget and actual"),
            ("accounts_by_year", "organizations by year in the yearly accounts"),
            ("payees", "payments to named payees"),
        ),
        (f"{level}_finances",),
    )


def finances_page(level, title, about):
    return Page(
        f"/{level}/finances/",
        title,
        about,
        (
            Section(
                "whole_accounts",
                "Revenue and spending of the whole government",
                "From the audited accounts: another count than the totals on the page about its spending.",
            ),
            Section(
                "balance_changes",
                "How the federal result changed once the year was closed",
                "The change is the final result less the monthly one. More revenue makes a result better, more spending makes it worse.",
                columns=(
                    ("fiscal_year", "Year", "text"),
                    ("monthly", "Result in the monthly accounts", "cad"),
                    ("final", "Result in the final accounts", "cad"),
                    ("change", "Change", "cad"),
                    ("revenue", "More revenue", "cad"),
                    ("program_spending", "More program spending", "cad"),
                    ("interest", "More interest", "cad"),
                    ("restated", "Final accounts corrected later", "yes_no"),
                ),
            ),
            Section("annual_accounts", "Spending and revenue in the yearly accounts"),
            Section("money_flow", "Where federal money comes from and goes"),
            Section("city_revenue", "Where the City’s money came from"),
            Section("revenue_by_kind", "What each kind of revenue brings in"),
            Section("businesses", "What Ontario’s own businesses bring in", "Forecasts, not results."),
            Section("revenue_sources", "Where the operating budget’s money comes from"),
            Section("development_charges", "What developers paid the City"),
            Section("debt.owed", "What the government owes"),
            Section("debt.owed_to_gdp", "What is owed beside the size of the economy"),
            Section("debt.owed_to_revenue", "What is owed beside a year’s revenue"),
            Section("debt.interest", "Interest on the debt"),
            Section("debt.interest_to_revenue", "Interest as a share of revenue"),
            Section("debt.interest_by_kind", "What the interest is paid on"),
            Section(
                "debt.rates",
                "Interest rates of the day",
                "What new borrowing costs, not what the government pays on its debt. Never set one against the other as cause and effect.",
            ),
            Section("city_finances.tax_levy", "Property tax billed"),
            Section("city_finances.tax_by_class", "Who pays the property tax"),
            Section("city_finances.debt", "What the City owes"),
            Section("city_finances.debt_by_purpose", "What the City borrowed for"),
            Section("city_finances.reserves", "What the City has set aside"),
            Section("city_finances.companies", "The companies the City owns"),
            Section(
                "uncollected.taxes_owed",
                "Taxes owed and not yet paid",
                "Never add these to the debts written off or to the losses: they are three counts of three things.",
            ),
            Section("uncollected.written_off", "Debts written off, forgiven or waived"),
            Section("uncollected.written_off_by", "Who gave up the most"),
            Section("uncollected.losses", "Public money and property lost"),
            Section("uncollected.losses_by", "Who reported the most losses"),
            Section(
                "tax_measures.largest",
                "The costliest tax measures",
                "Never add these up: each is estimated as if only it were ended.",
            ),
            Section("tax_measures.over_time", "The largest tax measures over the years"),
            Section("crown_corporations.largest", "The largest Crown corporations"),
            Section("crown_corporations.results", "Net income of the largest"),
            Section(
                "plan_by_type",
                "The plan and what was spent, by type",
                "The plan is the Main Estimates. Money approved during the year comes on top, so spending above it is not overspending.",
            ),
            Section("mid_year_requests.by_year", "Money asked for during the year"),
            Section("city_finances.staff", "Positions by service"),
            Section("city_finances.police", "Police staff"),
            Section("public_salaries.headcount", "People on the list"),
            Section("public_salaries.headcount_by_sector", "People on the list by sector"),
            Section("public_salaries.top_employers", "Employers with the most people listed"),
        ),
        (
            ("mid_year_requests.rows", "amounts asked for during the year, by ministry and program"),
            ("public_salaries.pay_distribution", "people on the salary list in each pay band, by year"),
            ("public_salaries.by_sector", "salary list by sector and year"),
            ("public_salaries.employers", "salary list by employer"),
            ("public_salaries.job_titles", "salary list by job title"),
        ),
        (level,),
    )


NOT_SPENDING = "Commitments at their full value when signed. Never add them to spending."
CENTRAL = "A list of its own, from CanadaBuys, holding many of the same contracts as the departments' disclosure. Never add the two."

PAGES = {
    "overview": Page(
        "/",
        "Where public money goes in Canada",
        "Where each $100 goes, the federal balance, and spending by the three governments side by side.",
        (
            Section("per_hundred", "Where each $100 goes"),
            Section(
                "federal_balance",
                "Federal revenue minus spending",
                "By the unaudited monthly accounts, before year-end changes; the last two figures of each year are from the final accounts. Below zero "
                "is a deficit. Dollars of each year, not adjusted for inflation.",
                columns=(
                    ("fiscal_year", "Year", "text"),
                    ("revenue", "Revenue", "cad"),
                    ("spending", "Spending", "cad"),
                    ("balance", "Revenue minus spending", "cad"),
                    ("final_spending", "Spending in the final accounts", "cad"),
                    ("final_balance", "Result in the final accounts", "cad"),
                    ("partial_label", "If not a full year", "text"),
                ),
            ),
            Section("federal_monthly", "Federal spending and revenue, month by month"),
            Section(
                "spending_by_level",
                "Spending by each government",
                "Read the columns side by side, never as a sum: transfers from one government are spent by another.",
            ),
            Section(
                "all_governments",
                "What every government in Canada spends together",
                "Every government in Canada as one, with money passed between them counted once. It is the only total here that takes "
                "in more than one government. Do not compare it with the other figures on this page.",
            ),
            Section(
                "all_governments_accounts",
                "Revenue and costs of every government together",
                "Another table than the one above, with depreciation as a cost: never mix the two.",
            ),
            Section("all_governments_debt", "What every government owes together"),
            Section("money_flow", "Where Ontario’s money comes from and goes"),
        ),
    ),
    "federal": government_page(
        "federal",
        "Government of Canada",
        "Federal spending by month, sector, department and type, budgets, results and payees.",
    ),
    "ontario": government_page(
        "ontario",
        "Ontario",
        "Provincial spending by quarter, sector and ministry, plans, school boards and suppliers.",
    ),
    "toronto": government_page(
        "toronto",
        "City of Toronto",
        "What the City spends each year by sector and service, and the budgets it approves.",
    ),
    "federal_finances": finances_page(
        "federal",
        "Federal finances",
        "Federal revenue, debt and interest, taxes not collected, tax measures and Crown corporations.",
    ),
    "ontario_finances": finances_page(
        "ontario",
        "Ontario’s finances",
        "Ontario's revenue, debt and interest, money asked for during the year, and the public salary list.",
    ),
    "toronto_finances": finances_page(
        "toronto",
        "Toronto’s finances",
        "The City's revenue, property tax, debt, reserves, companies and staff.",
    ),
    "explore": Page(
        "/explore/",
        "Explore the spending",
        "From a whole government down to a sector, organization, program, type of spending and single records, for any year.",
        (
            Section(
                "levels",
                "What can be explored",
                "The figures are in files of their own, by government, year and organization: see the data catalogue.",
                columns=(
                    ("level", "Government", "level"),
                    ("amount_label", "Amounts are", "text"),
                    ("first_year", "First year", "text"),
                    ("last_year", "Last year", "text"),
                    ("headline", "Newest year", "text"),
                ),
            ),
        ),
    ),
    "sectors": Page(
        "/sectors/",
        "Sectors",
        "The same twelve sectors for each government, per resident and over time.",
        (
            Section(
                "by_government",
                "Spending by sector and government",
                "Each government's own dollars, then dollars per resident of that government after inflation. Never add across a row.",
                columns=(
                    ("label", "Sector", "text"),
                    ("federal", "Federal", "cad"),
                    ("ontario", "Ontario", "cad"),
                    ("toronto", "Toronto", "cad"),
                    ("federal_per_capita", "Federal, per person", "cad"),
                    ("ontario_per_capita", "Ontario, per person", "cad"),
                    ("toronto_per_capita", "Toronto, per person", "cad"),
                ),
            ),
            Section("comparisons", "One sector, government by government"),
        ),
    ),
    "contracts": Page(
        "/contracts/",
        "Contracts and grants",
        "Contracts by size, year and award method, the largest vendors, growth after award, and grants.",
        (
            Section(
                "size_bands",
                "Federal contracts by size",
                NOT_SPENDING,
                columns=(
                    ("label", "Size", "text"),
                    ("contracts", "Contracts", "count"),
                    ("value", "Value", "cad"),
                    ("contract_share", "Share of contracts", "percent"),
                    ("value_share", "Share of value", "percent"),
                    ("non_competitive_value", "Awarded without competition", "cad"),
                    ("advance_notice_value", "Awarded after an advance notice", "cad"),
                ),
            ),
            Section("contracts_by_year", "Contracts signed each year", NOT_SPENDING),
            Section(
                "non_competitive_share_by_count",
                "Contracts awarded without competition: by number of contracts",
                "There can be good reasons to skip an open call, such as an emergency or a patent.",
            ),
            Section("non_competitive_share", "Contracts awarded without competition: by value"),
            Section("count_by_method", "Federal contracts by award method"),
            Section("value_by_method", "Federal contract value by award method", NOT_SPENDING),
            Section("bids_received", "Bids received on competitive federal contracts"),
            Section(
                "central_share_by_count",
                "Central buying department’s contracts awarded without competition: by number of contracts",
                CENTRAL,
            ),
            Section(
                "central_share",
                "Central buying department’s contracts awarded without competition: by value",
                CENTRAL,
            ),
            Section(
                "central_count_by_method", "Central buying department’s contracts by award method", CENTRAL
            ),
            Section("growth_chart", "Federal contracts that grew the most"),
            Section("top_vendors", "Largest federal vendors", NOT_SPENDING),
            Section("top_vendors_toronto", "Largest Toronto vendors", NOT_SPENDING),
            Section("consulting", "Toronto spending on consultants"),
            Section("grants_by_year", "Grants agreed each year", NOT_SPENDING),
            Section("top_recipients", "Largest federal grant recipients", NOT_SPENDING),
            Section(
                "batch_reports",
                "Paid to many recipients in one entry (batch reports)",
                "Federal grants reported as one amount for everyone a program paid. They are in every total of grants, and in no ranking of "
                "recipients.",
            ),
            Section(
                "batch_programs",
                "Batch reports by program",
                columns=(
                    ("program", "Program", "text"),
                    ("organization", "Department", "text"),
                    ("value", "Value", "cad"),
                    ("entries", "Entries", "count"),
                    ("years", "Years", "text"),
                ),
            ),
            Section("grants_by_organization", "Federal grants by department", NOT_SPENDING),
            Section("grants_by_program", "Federal grants by program", NOT_SPENDING),
            Section("grants_by_recipient_type", "Federal grants by type of recipient", NOT_SPENDING),
        ),
        (
            ("organizations", "organizations, with how their contracts were awarded"),
            ("contract_growth", "contracts that at least doubled after award"),
            ("contracts", "largest contracts"),
            ("grants", "largest grants"),
            ("small_contracts", "federal purchases of $10,000 or less, by department"),
        ),
    ),
    "infrastructure": Page(
        "/infrastructure/",
        "Infrastructure",
        "Projects each government pays for: how many, how far along, and the costliest.",
        (
            Section(
                "top_projects",
                "The costliest projects",
                "One government at a time: several can pay for the same project, so never add the lists.",
            ),
            Section(
                "project_totals",
                "How far along the projects are",
                columns=(
                    ("level", "Government", "level"),
                    ("projects", "Projects", "count"),
                    ("complete", "Complete", "count"),
                    ("under_construction", "Under construction", "count"),
                    ("planning", "Planning", "count"),
                    ("other_status", "Status not stated", "count"),
                    ("with_cost", "With a published cost", "count"),
                    ("total_cost", "Total published cost", "cad"),
                    ("named_elsewhere", "Also named on another list", "count"),
                ),
            ),
            Section("ward_capital", "Planned capital spending by ward"),
        ),
        (("project_map", "projects with a published location"),),
    ),
    "transportation": Page(
        "/transportation/",
        "Transportation",
        "What the TTC costs and who pays, GO's subsidy, transit trips, federal funds for cities, projects finished late, highways and gas tax.",
        (
            Section(
                "ttc_who_pays",
                "What a TTC trip costs and who pays",
                "Dollars for each trip. Depreciation and interest are not in the cost.",
            ),
            Section(
                "ttc_cost_index",
                "The TTC’s cost and trips against the last year before the pandemic: cost of running it",
                "That year is 100%.",
            ),
            Section(
                "ttc_trips_index",
                "The TTC’s cost and trips against the last year before the pandemic: trips",
                "That year is 100%.",
            ),
            Section("ttc_net_cost", "Cost of each TTC trip beyond what riders pay"),
            Section(
                "signals",
                "The TTC under “worth a closer look”",
                "Rules the TTC's figures match. A prompt for a closer look, not proof of waste. Name one only with its rule and ordinary "
                "reason. The two can be about the same dollars: never add their amounts.",
                named_in="initiatives",
            ),
            Section(
                "ttc_running_funding",
                "Each government’s part of the TTC: running costs",
                "Dollars for each resident of Toronto. The first column also holds what the TTC earned besides fares.",
            ),
            Section(
                "ttc_building_funding",
                "Each government’s part of the TTC: building",
                "Dollars for each resident of Toronto. What the City paid itself is not published by service.",
            ),
            Section(
                "ttc_against_past",
                "The TTC against its own past",
                "The part of the running cost that fares pay, each year.",
            ),
            Section(
                "transit_tests",
                "Both tests for each larger Ontario service",
                "Newest year. Against its own past: the part of the cost fares pay is further below its average than the signal's margin. Against "
                "the others: a trip's cost beyond fares is in the highest quarter.",
                columns=(
                    ("municipality", "Service", "text"),
                    ("fare_share", "Cost paid by fares", "percent"),
                    (
                        "fare_share_before",
                        f"Average, {FARE_BASE_YEARS[0]} to {FARE_BASE_YEARS[1]}",
                        "percent",
                    ),
                    ("below_past", "Further below its past than usual", "yes_no"),
                    ("net_cost_per_trip", "Cost of a trip beyond fares", "cad_each"),
                    ("above_peers", "In the highest quarter", "yes_no"),
                    ("trips", "Trips", "count"),
                ),
            ),
            Section(
                "transit_compared",
                "The TTC beside other Ontario transit",
                "Cost of each trip beyond what riders paid, lowest first. The services differ in size and kind.",
            ),
            Section(
                "ttc_budget",
                "The TTC’s approved operating budget",
                "What council approved, not what was spent. Counted another way than the costs above: never subtract one from the other.",
            ),
            Section(
                "ttc_budget_changes",
                "The TTC’s budget each year, beside prices and trips",
                "Changes from the year before.",
                columns=(
                    ("year", "Year", "text"),
                    ("budget", "Budget approved", "cad"),
                    ("budget_change", "Budget", "percent"),
                    ("prices_change", "Prices in Toronto", "percent"),
                    ("trips_change", "Trips", "percent"),
                    ("cost_change", "What running it cost", "percent"),
                ),
            ),
            Section("ttc_capital", "What the TTC’s building budget is for"),
            Section("ttc_projects", "The TTC’s ten-year building plan"),
            Section("ttc_pay", "TTC staff on Ontario’s salary list"),
            Section(
                "ttc_audits",
                "Auditor general’s reports about the TTC",
                "Titles and dates only. This site has not read the reports marked No, and says nothing about what they found.",
                columns=(
                    ("title", "Report", "link"),
                    ("published", "Published", "text"),
                    ("is_read", "Read by this site", "yes_no"),
                ),
            ),
            Section(
                "ttc_long_run", "TTC trips since 1985", "The TTC's own count, then the City's yearly return."
            ),
            Section(
                "city_fund",
                "Toronto’s part of the federal fund for cities",
                "The same money from both ends: what Ottawa sets aside, and what the City counts as income from it. Never add the two.",
            ),
            Section(
                "fund_cities",
                "The federal fund for cities, by municipality",
                "Money set aside, not spent. It is already in the cities' income and in Ottawa's transfers: add it to neither.",
            ),
            Section(
                "transit_fund",
                "The federal transit fund over ten years",
                "Money set aside for ten years, by transit service. Never compare it with a single year.",
            ),
            Section(
                "trips_monthly",
                "Transit trips by month",
                "All transit in Canada takes in the other two: never add them.",
            ),
            Section("go_subsidy", "Ontario’s subsidy for each GO trip"),
            Section("transit_projects", "The costliest transit projects on Ontario’s list"),
            Section(
                "late_projects",
                "Federal transport projects that finished late",
                "A year or more after the newest planned date, as a share of finished projects.",
            ),
            Section("highways", "Ontario’s highway contracts by expected cost"),
            Section(
                "organizations",
                "Transport spending by organization",
                "One government at a time: never add the lists.",
            ),
        ),
        (
            ("initiatives", "the TTC as the closer-look page lists it"),
            ("ttc_contracts", "City contracts that name the TTC"),
            ("late_project_list", "federal transport projects finished a year or more late"),
            ("gas_tax", "municipalities, with their provincial gas tax money for transit"),
            (
                "transit_fund_list",
                "transit services in Canada, with their ten-year part of the federal transit fund",
            ),
        ),
    ),
    "health": Page(
        "/health/",
        "Health",
        "Ontario's health spending, the Canada Health Transfer, programs, hospitals, care homes and Toronto's health services.",
        (
            Section("spending", "Ontario’s health spending"),
            Section(
                "transfer",
                "The Canada Health Transfer to Ontario",
                "Paid into Ontario's general revenue. Years still to come are what the law sets, not money paid.",
            ),
            Section("transfer_share", "The transfer against Ontario’s health spending"),
            Section(
                "program_spending",
                "The largest health programs",
                "Not a breakdown of the total: some money is counted twice, and the entry that takes it off is set apart.",
            ),
            Section("programs_vs_plan", "Spending against the plan"),
            Section("largest_hospitals", "Hospitals that get the most operating money"),
            Section(
                "institutions",
                "The hospitals’ own books",
                "Mostly the Province's own health spending, seen by those who receive it. Never add it to the spending above.",
            ),
            Section(
                "care_private",
                "What care homes take in and spend: privately run",
                "Includes what residents pay. Not public spending.",
            ),
            Section(
                "care_public",
                "What care homes take in and spend: publicly run",
                "Includes what residents pay. Not public spending.",
            ),
            Section("city_services", "What the City’s health services cost"),
            Section(
                "city_funding",
                "Who paid for the City’s health services",
                columns=(
                    ("service", "Service", "text"),
                    ("cost", "Cost", "cad"),
                    ("from_province", "Grants from Ontario", "cad"),
                    ("from_ottawa", "Grants from Ottawa", "cad"),
                    ("fees", "Fees", "cad"),
                    ("city", "Left for the City", "cad"),
                ),
            ),
            Section(
                "ambulances",
                "Ambulances that arrived in time in Toronto",
                "Against the City's own target. Other services set other targets, so do not compare them.",
            ),
            Section("ambulance_trend", "Urgent calls reached in time in Toronto, over the years"),
            Section("ambulance_calls", "Emergency calls to Toronto’s ambulances"),
            Section(
                "ambulance_wait",
                "How long the most urgent calls wait in Toronto",
                "Minutes within which nine of ten life-threatening calls were reached.",
            ),
            Section("older_people", "Older people in Ontario"),
        ),
        (
            ("agreements", "federal payments to Ontario for health besides the transfer"),
            ("programs", "health programs, with plan and spending"),
            ("hospitals", "hospital corporations, with their operating money by year"),
        ),
    ),
    "flags": Page(
        "/flags/",
        "Worth a closer look",
        "Programs, organizations and contracts that match a fixed rule. Prompts for a closer look, not proof of waste.",
        (
            Section(
                "signals",
                "The rules, and how many match each",
                "The first that match each rule are named here, in the order the page lists them; all of them are in `initiatives` in the data "
                "file. Name one only together with its rule and the ordinary reason. Signals can be about the same dollars: never add their "
                "amounts.",
                named_in="initiatives",
                each="id",
            ),
            Section("year_end", "Records by month of the fiscal year"),
        ),
        (
            ("initiatives", "programs and organizations that match a rule"),
            ("month_profile", "share of the year by month, by number and value"),
        ),
    ),
    "politicians": Page(
        "/politicians/",
        "Politicians",
        "What members are paid, spend and declare, and how parties vote.",
        (
            Section(
                "expense_spread",
                "Expenses, by group of members",
                "Members' own pay is not in these. Most of an MP's office spending is staff pay. The groups report different things, so do not "
                "compare them.",
            ),
            Section("expenses_over_time", "MPs’ office expenses by type"),
            Section(
                "purchases",
                "What MPs’ offices spent on",
                "Travel, hospitality and purchases, line by line. Staff pay is not in it.",
            ),
            Section("purchases_over_time", "What MPs’ offices spent on, quarter by quarter"),
            Section("senate_purchases", "Trips and events senators itemized"),
            Section(
                "ontario_claims",
                "Travel, meals and hospitality of Ontario’s ministries",
                "Paid by the ministries, not by the legislature: another purse than members' own expenses.",
            ),
            Section(
                "declarations_by_kind",
                "Gifts, trips and other declarations",
                "Counts, not dollars. Declaring is what the rules ask for, not a sign of wrongdoing.",
            ),
            Section(
                "penalties_by_office",
                "Penalties and compliance orders by kind of office",
                "For reports that were late or incomplete. Nobody is named.",
            ),
            Section("party_agreement", "How often parties vote the same way", newest=True),
            Section(
                "council_division",
                "How split Toronto council’s votes were",
                columns=(
                    ("term", "Term", "text"),
                    ("votes", "Votes", "count"),
                    ("unanimous", "Unanimous", "percent"),
                    ("lopsided", "Under a quarter against", "percent"),
                    ("divided", "A quarter or more against", "percent"),
                ),
            ),
            Section(
                "attendance.by_term",
                "How often council members came to council",
                "Absence has many ordinary reasons, such as illness, leave or another meeting for the City at the same time.",
            ),
            Section("mp_pay_history", "Base pay of an MP over time"),
            Section(
                "pay_rates",
                "Pay rates by role",
                columns=(
                    ("role", "Role", "text"),
                    ("level", "Government", "level"),
                    ("annual_salary", "Yearly rate", "cad"),
                    ("effective_date", "In effect from", "text"),
                ),
            ),
        ),
        (
            ("people", "sitting members, with pay and expenses, in order of name"),
            ("dissent", "votes with the most members against their own party"),
            ("votes", "recorded votes"),
            ("scorecards", "voting records by member"),
            ("bills", "bills"),
            ("ontario_pay_rules", "positions whose pay Ontario law sets"),
            ("council_expenses", "Toronto council expenses by member and year"),
            ("officials_expenses", "travel and hospitality of ministers and officials, by department"),
        ),
    ),
    "politics_money": Page(
        "/money-in-politics/",
        "Money in politics",
        "Contributions to federal parties and candidates and in Toronto’s 2018 election, what the public pays towards parties, and who lobbies whom in Toronto.",
        (
            Section(
                "party_ranking",
                "Contributions to each party",
                "Private money, not public spending: never add it to any. Donors are not named here.",
            ),
            Section("parties_over_time", "Contributions to each party over the years"),
            Section(
                "recipient_types",
                "Who receives contributions",
                "Never add the kinds of recipient together: parties and riding associations pass money to each other.",
            ),
            Section("donors_to_parties", "Who gave to parties"),
            Section("donors_to_candidates", "Who gave to candidates and riding associations"),
            Section(
                "gift_sizes",
                "How large the gifts were",
                columns=(
                    ("party", "Party", "text"),
                    ("up_to_200", "$200 or less", "cad"),
                    ("up_to_500", "Above $200, to $500", "cad"),
                    ("up_to_1000", "Above $500, to $1,000", "cad"),
                    ("above_1000", "Above $1,000", "cad"),
                ),
            ),
            Section("top_ridings", "Riding associations that received most"),
            Section(
                "public_support",
                "Election costs paid back and the allowance to parties",
                "Public money. It is counted another way than contributions and than the tax credit: never add them.",
            ),
            Section(
                "tax_credit", "What the tax credit costs", "Tax not collected: an estimate, not spending."
            ),
            Section("ontario_support", "What Ontario pays its parties"),
            Section(
                "city_offices",
                "Contributions to Toronto’s candidates in 2018, by office",
                "Private money, not public spending. The only election the City publishes as data.",
            ),
            Section("city_mayor", "Contributions to candidates for mayor of Toronto"),
            Section(
                "city_gift_sizes",
                "How large the contributions to Toronto’s candidates were",
                "Without what candidates and their spouses gave themselves.",
                columns=(
                    ("office", "Office", "text"),
                    ("up_to_200", "$200 or less", "cad"),
                    ("up_to_500", "Above $200, to $500", "cad"),
                    ("up_to_1000", "Above $500, to $1,000", "cad"),
                    ("above_1000", "Above $1,000", "cad"),
                ),
            ),
            Section(
                "city_contacts",
                "Contacts that lobbyists reported in Toronto",
                "A contact is one office-holder contacted on one day about one registration, by e-mail as well as in person. It does not show what "
                "was said or what came of it: never set it beside a contract or a vote as if one led to the other.",
            ),
            Section("city_contacted", "Offices that lobbyists contacted most in Toronto"),
            Section(
                "city_members",
                "Lobbyists’ contacts with each member of Toronto’s council",
                "Lobbyists decide whom to contact. The number says nothing about how a member acted.",
                columns=(
                    ("member", "Member", "text"),
                    ("contacts", "Contacts, with staff", "count"),
                    ("in_person", "With the member", "count"),
                    ("before", "The year before", "count"),
                ),
            ),
            Section(
                "city_subjects",
                "What lobbyists contacted Toronto about",
                "A contact can count under up to three subjects: never add them.",
            ),
            Section(
                "city_clients",
                "Whom lobbyists worked for in Toronto",
                "Only clients that are plainly organizations are named. Lobbyists are not named.",
            ),
            Section(
                "city_funding",
                "Lobbying clients in Toronto that say they get government money",
                "The registry's own question, without amounts. It does not connect the money with the lobbying.",
            ),
            Section(
                "lobbying", "Active lobbying registrations in Ontario", "A registration is not a meeting."
            ),
            Section(
                "missing",
                "What is missing",
                columns=(
                    ("source", "Source", "text"),
                    ("level", "Government", "text"),
                    ("status", "Status", "text"),
                    ("reason", "What happened", "text"),
                ),
            ),
        ),
    ),
    "votes": Page(
        "/votes/",
        "Votes on public money",
        "Budget, supply and tax votes, by party. Voting for money is not the same as being responsible for it.",
        (Section("levels", "Votes that decided a money measure"),),
    ),
    "ridings": Page(
        "/ridings/",
        "Grants by riding",
        "Federal grants by the riding their recipient is based in, and how many can be tied to one.",
        (
            Section(
                "coverage",
                "How many grants can be tied to a riding",
                columns=(
                    ("fiscal_year", "Year", "text"),
                    ("linked", "Tied to a riding and its member", "count"),
                    ("no_riding_stated", "No riding stated", "count"),
                    ("not_matched", "Riding or date not matched", "count"),
                ),
            ),
        ),
        (
            ("years", "years, with the value of grants and how many are tied to a riding"),
            ("ridings", "ridings, with who held each and its grants by year"),
        ),
    ),
    "about": Page(
        "/about/",
        "About the data",
        "Every way of counting side by side, and every source with its years, licence and limits.",
        (
            Section("counting", "Ways of counting"),
            Section(
                "sources",
                "Sources",
                columns=(
                    ("name", "Source", "link"),
                    ("level", "Government", "level"),
                    ("counted_as", "Counted as", "text"),
                    ("covers", "Years", "text"),
                    ("data_through", "Data through", "text"),
                    ("licence", "Licence", "text"),
                    ("caveat", "Limits", "text"),
                ),
                each="level",
            ),
            Section(
                "licences",
                "Licences",
                "What each publisher asks of anyone who repeats its figures, in short. Read its own page before relying on this.",
                columns=(
                    ("name", "Licence", "link"),
                    ("conditions", "Conditions", "text"),
                    ("attribution", "Attribution asked for", "text"),
                    ("read", "Read on the publisher's page", "yes_no"),
                    ("checked", "Checked", "text"),
                ),
            ),
            Section(
                "held",
                "Held, not published",
                "Data whose publisher asks for written consent before it is reused. No figure from it is on this site until the publisher agrees.",
                columns=(
                    ("publisher", "Publisher", "text"),
                    ("name", "What it is", "text"),
                    ("level", "Government", "level"),
                    ("needs", "Awaiting", "text"),
                ),
            ),
            Section(
                "consents",
                "Consents given",
                "Publishers whose terms ask for written consent, and who gave it.",
                columns=(
                    ("publisher", "Publisher", "text"),
                    ("date", "Date", "text"),
                    ("given_by", "Given by", "text"),
                    ("covers", "What it allows", "text"),
                ),
            ),
            Section(
                "unavailable",
                "Not available yet",
                "Sources wanted but not had in full. Gaps on the site often trace back to one of these.",
                columns=(
                    ("source", "Source", "text"),
                    ("level", "Government", "text"),
                    ("status", "Status", "text"),
                    ("reason", "What happened", "text"),
                ),
            ),
        ),
    ),
}


@dataclass(frozen=True)
class Files:
    """Data files that are not a page's own.

    ``path`` is under data/, with a {name} for each part that varies and ``names`` saying where its
    values are. ``described_in`` is the path of the file that gives the sources of these, where
    they do not repeat them.
    """

    path: str
    title: str
    about: str
    page: str | None = None
    names: tuple[tuple[str, str], ...] = ()
    described_in: str | None = None


LEVEL_NAMES = ("level", ", ".join(LEVELS))
EXPLORER = "explore/{level}/index"
FILES = (
    Files(
        "governments",
        "Who governed when",
        "Prime ministers, premiers and mayors with their terms, for the bands behind lines over time.",
    ),
    Files(
        "contracts/possible_duplicates",
        "Grants and contracts that may be listed twice",
        "Groups that share their organization, name, day and amount under different references. All of them are counted.",
        "contracts",
    ),
    Files(
        "infrastructure/{level}",
        "Infrastructure projects of one government",
        "Each project with its status, dates, cost and municipality, costliest first.",
        "infrastructure",
        (("level", "`level` in `project_totals.rows` of /data/infrastructure.json"),),
    ),
    Files(
        "federal_finances/written_off",
        "Debts the federal government gave up",
        "Each organization's debts written off, forgiven, remitted or waived, by law and year. No person is named.",
        "federal_finances",
    ),
    Files(
        "federal_finances/losses",
        "Losses of federal money and property",
        "Each organization's losses by kind and year, and what became of them.",
        "federal_finances",
    ),
    Files(
        "federal_finances/tax_measures",
        "What each federal tax measure costs",
        "The newest estimate and the newest projection for each. They cannot be added up.",
        "federal_finances",
    ),
    Files(
        "federal_finances/crown_corporations",
        "Federal Crown corporations",
        "Each corporation's income, costs, result and dividends by year.",
        "federal_finances",
    ),
    Files(
        "ontario/school_boards",
        "Ontario's school boards",
        "Each board's plan, spending, administration and result by school year.",
        "ontario",
    ),
    Files(
        "politicians/attendance",
        "Attendance at Toronto council",
        "Sessions listed for each member and attended, by term, in order of name. Absence has many ordinary reasons.",
        "politicians",
    ),
    Files(
        "politicians/largest_purchases",
        "Largest lines of MPs' expense reports",
        "Trips, events, contracts and purchases of MPs' offices since July 2020, largest first: an order of purchases, not of members.",
        "politicians",
    ),
    Files(
        "politicians/senate_contracts",
        "Contracts of the Senate",
        "Contracts of the Senate Administration and of senators' offices since April 2019, each once, at its value.",
        "politicians",
    ),
    Files(
        "politicians/trips",
        "Trips of MPs that someone else paid for",
        "Who went where, when, and which organization paid, newest first. No cost is published.",
        "politicians",
    ),
    Files(
        "politicians/ontario_ministries",
        "Travel, meals and hospitality by Ontario ministry",
        "Claims by year, ministry and role, without names.",
        "politicians",
    ),
    Files(
        "politicians/ontario_ministers",
        "Travel, meals and hospitality of Ontario's ministers",
        "Claims of ministers and parliamentary assistants by year, in order of name.",
        "politicians",
    ),
    Files(
        "politicians/members/{member}",
        "One MP or senator",
        "What their office spent on by year, the largest lines of their reports, and what they declared to the ethics commissioner.",
        "politicians",
        (("member", "`file` in `people.rows` of /data/politicians.json"),),
    ),
    Files(
        "transportation/community_building_fund",
        "The federal fund for cities, by recipient",
        "What the Canada Community-Building Fund sets aside for each municipality: newest year, the year before, and all years.",
        "transportation",
    ),
    Files(
        "politics_money/city_candidates",
        "Contributions to Toronto’s candidates in 2018",
        "What each candidate for council or a school board received. Those with fewer than five contributions are left out.",
        "politics_money",
    ),
    Files(
        "politics_money/city_clients",
        "Whom lobbyists work for in Toronto",
        "Organizations with a recent contact or an active registration in the City's registry.",
        "politics_money",
    ),
    Files(
        "politics_money/ridings",
        "Contributions by riding",
        "What riding associations and candidates received by riding, party and year.",
        "politics_money",
    ),
    Files(
        "votes/{level}",
        "Votes on public money of one government",
        "Every bill or motion on money, each vote on it, and how each member voted.",
        "votes",
        (("level", "`level` in `levels` of /data/votes.json"),),
    ),
    Files(
        EXPLORER,
        "Index of one government's spending",
        "Its years, organizations, sources, and what is not published.",
        "explore",
        (LEVEL_NAMES,),
    ),
    Files(
        "explore/{level}/years/{year}",
        "One government's spending in one year",
        "Sectors, and organizations in each sector.",
        "explore",
        (LEVEL_NAMES, ("year", "`fiscal_year` in `years` of the government's index file")),
        EXPLORER,
    ),
    Files(
        "explore/{level}/organizations/{organization}",
        "One organization in every year",
        "Programs, types of spending, plans, staff, ministers, signals and the largest records.",
        "explore",
        (LEVEL_NAMES, ("organization", "`id` in `organizations` of the government's index file")),
        EXPLORER,
    ),
    Files(
        "explore/{level}/payees/{organization}",
        "Who one organization paid",
        "Payments by program or type of service and year, with the largest named payees.",
        "explore",
        (
            LEVEL_NAMES,
            (
                "organization",
                "`id` of an organization whose file has `payee_kinds` that are not empty",
            ),
        ),
    ),
    Files(
        "explore/{level}/separate/{measure}",
        "Accounts of one government that are counted another way",
        "Kept apart because they cannot be added to the steps of the explorer.",
        "explore",
        (LEVEL_NAMES, ("measure", "`key` in `separate_measures` of the government's index file")),
    ),
)

# What anyone who repeats a figure has to keep. Printed in every summary, llms.txt and the catalogue.
RULES = (
    "Never add the federal, Ontario and Toronto figures together: money one government passes to another is counted by both. Only "
    "the figure for all governments together, on the overview page, takes the transfers out.",
    "Never add contracts or grants to spending. They are commitments at their full value, which can be paid out over many years.",
    "Compare two figures only when they are counted the same way. Quote each with its “counted as” and its period.",
    "A signal under “Worth a closer look” is a prompt for a closer look, not proof of waste or wrongdoing.",
    "Do not work out a change across a break in a series, or from a period marked as incomplete or not finished.",
)
