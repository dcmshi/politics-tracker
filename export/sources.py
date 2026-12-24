"""What each loaded source is, in words for the reader: name, link, licence, limits, and the way
it counts money.

Keys of SOURCES are the ``source`` values the loaders write. A source missing here still appears
on the About page, under its loader name, so a new loader never breaks the export.

Text in {braces} is filled in from the data by export/facts.py. Which years a source covers is
never written here: the export reads that from the data too (Database.coverage).
"""

from dataclasses import dataclass

OPEN_CANADA = "https://open.canada.ca/data/en/dataset/"
OPEN_TORONTO = "https://open.toronto.ca/dataset/"
STATCAN = "https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid="

OGL_CANADA = "Open Government Licence – Canada"
OGL_ONTARIO = "Open Government Licence – Ontario"
OGL_TORONTO = "Open Government Licence – Toronto"
STATCAN_LICENCE = "Statistics Canada Open Licence"
COMMONS_PERMISSION = "Speaker's Permission, House of Commons"
COMMONS_OPEN_DATA = "House of Commons open data"
PARLIAMENT_NOTICE = "Parliament of Canada, Important Notices"
LIBRARY_NOTICE = "Library of Parliament, Notices"
SENATE_TERMS = "Senate of Canada, Intellectual Property"
OLA_TERMS = "Legislative Assembly of Ontario, terms of use"
ONTARIO_TERMS = "Ontario.ca Terms of Use"
ONTARIO_COPYRIGHT = "King's Printer for Ontario, copyright information"
ONTARIO_LAW = "King's Printer for Ontario, legal materials"
SALARY_ACT = "Public Sector Salary Disclosure Act"
FAO_NOTICE = "© King's Printer for Ontario, no terms given"
CIHI_TERMS = "CIHI Terms of Use"
TORONTO_COPYRIGHT = "City of Toronto, copyright information"


@dataclass(frozen=True)
class Licence:
    """What a publisher's terms ask of a site that repeats its figures. Kept to what the terms say."""

    url: str
    conditions: str
    # The words the publisher asks for. {name} and {date} are the source's own.
    attribution: str | None = None
    # False when the page refused us and only a search engine's extract of it was seen.
    read: bool = True
    checked: str = "2026-12-24"


ANY_USE = "Any lawful use, commercial too. No suggestion of official status or endorsement."
CROWN = (
    "Non-commercial reproduction is allowed when the source is credited, Crown copyright is acknowledged and the content is not "
    "altered. Commercial reproduction needs a licence."
)

# The name a source gives as its licence -> its terms.
LICENCES = {
    OGL_CANADA: Licence(
        "https://open.canada.ca/en/open-government-licence-canada",
        ANY_USE,
        "Contains information licensed under the Open Government Licence – Canada.",
    ),
    OGL_ONTARIO: Licence(
        "https://www.ontario.ca/page/open-government-licence-ontario",
        "Any use, commercial too. Personal information is not covered.",
        "Contains information licensed under the Open Government Licence – Ontario.",
        read=False,
    ),
    OGL_TORONTO: Licence(
        "https://www.toronto.ca/city-government/data-research-maps/open-data/open-data-licence/",
        ANY_USE,
        "Contains information licensed under the Open Government Licence – Toronto.",
    ),
    STATCAN_LICENCE: Licence(
        "https://www.statcan.gc.ca/en/terms-conditions/open-licence",
        "Any lawful use, commercial too, if the figures are repeated accurately. No suggestion of endorsement, and no linking with other "
        "databases to identify a person, business or organization.",
        "Adapted from {name}, {date}. This does not constitute an endorsement by Statistics Canada of this product.",
    ),
    COMMONS_PERMISSION: Licence(
        "https://www.ourcommons.ca/en/important-notices",
        "Proceedings may be reproduced if accurate and not presented as official. Not for commercial purposes.",
    ),
    COMMONS_OPEN_DATA: Licence(
        "https://www.ourcommons.ca/en/open-data",
        "No licence text. The House lists this as open data, which it defines as “freely shared, used and built on without restrictions”. "
        "Its written permission names only proceedings.",
    ),
    PARLIAMENT_NOTICE: Licence(
        "https://www.parl.ca/ImportantNotices-e.html",
        "Under copyright: permission to reproduce or use the content “may be sought from the appropriate source”. The House of Commons also "
        "lists LEGISinfo's bills as open data.",
    ),
    LIBRARY_NOTICE: Licence(
        "https://lop.parl.ca/sites/PublicWebsite/default/en_CA/Notices",
        "Permission to reproduce or otherwise use the content “must be obtained from the Library prior to use”.",
    ),
    SENATE_TERMS: Licence(
        "https://sencanada.ca/en/intellectual-property/",
        "Documents other than proceedings may be reproduced for non-commercial use if accurate, with the Senate named as author, the "
        "title, and a statement that it is a copy of the version at the linked address. Not to be shown as official or endorsed.",
    ),
    OLA_TERMS: Licence(
        "https://www.ola.org/en/office-assembly/copyright-privacy",
        "Excerpts may be used if the use is reasonable, fair and non-commercial, and credits the Assembly.",
    ),
    ONTARIO_TERMS: Licence(
        "https://www.ontario.ca/page/terms-use",
        f"Refers to the King's Printer's copyright page. {CROWN}",
        read=False,
    ),
    ONTARIO_COPYRIGHT: Licence("https://www.ontario.ca/page/copyright-information", CROWN, read=False),
    ONTARIO_LAW: Licence(
        "https://www.ontario.ca/page/copyright-information",
        "Laws may be reproduced free and without permission if accurate, with the notice “© King's Printer for Ontario” and the year "
        "of first publication, and a statement that the copy is not an official version.",
        read=False,
    ),
    SALARY_ACT: Licence(
        "https://data.ontario.ca/dataset/public-sector-salary-disclosure-2020",
        "The Ontario Data Catalogue gives this Act as the licence and says the data “is open”. It states no terms for reuse.",
    ),
    FAO_NOTICE: Licence(
        "https://fao-on.org/en/reports/?series=expenditure-monitor",
        "The office's reports carry this copyright notice. We found no terms of use on its site.",
    ),
    CIHI_TERMS: Licence(
        "https://www.cihi.ca/en/about-cihi/terms-of-use",
        "Free to use and reproduce for “education, non-commercial research, internal reference and private study”, with the institute "
        "credited as the source. Any other use needs its written permission.",
    ),
    TORONTO_COPYRIGHT: Licence(
        "https://www.toronto.ca/home/copyright-information/",
        "The website may not be copied or published without the copyright owner's written permission, except as copyright law allows.",
    ),
}


def attribution(name, source, date):
    """The words a licence asks for, filled in for one source. None when it asks for none."""
    words = LICENCES[name].attribution if name in LICENCES else None
    return words and words.format(name=source, date=date or "date not stated")


def licence_rows(names):
    """The terms of each licence named, as the About page and the catalogue list them."""
    general = {"name": "[name of the source]", "date": "[date of its data]"}
    return [
        {
            "name": name,
            "url": terms.url,
            "conditions": terms.conditions,
            "attribution": terms.attribution and terms.attribution.format(**general),
            "read": terms.read,
            "checked": terms.checked,
        }
        for name, terms in LICENCES.items()
        if name in names
    ]


# Runs of the accountability loader that only link and reshape data listed here under its own
# source. They are in the load log, but are not something a reader can look up.
DERIVED = {f"accountability.{part}" for part in ("all", "federal", "ontario", "toronto")}


@dataclass(frozen=True)
class Basis:
    """One way of counting money. Two figures can be compared only if they share one."""

    label: str  # completes "Counted as ..."
    definition: str  # one sentence or two, for a reader who asks why another figure differs
    # The rows of core.spending that add up to it, for one that covers a government's spending.
    source: str | None = None
    measure: str = "actual"
    leaves_out: tuple[str, ...] = ()  # categories


BASES = {
    # --- A whole government's spending ---
    "federal_costs": Basis(
        "all federal costs, monthly accounts",
        "Every cost in the month it arises, including Employment Insurance, benefits paid through the tax system and all interest. "
        "Unaudited.",
        "federal.fiscal_monitor",
    ),
    "federal_departments": Basis(
        "department spending approved by Parliament",
        "What departments and agencies spent of the money Parliament approved. Leaves out Employment Insurance and benefits paid "
        "through the tax system.",
        "federal.infobase_org",
    ),
    "federal_programs": Basis(
        "department spending by program",
        "The same department spending, for programs that are published. The two security agencies publish none.",
        "federal.infobase_program",
    ),
    "purpose": Basis(
        "spending by purpose, Statistics Canada method",
        "Spending sorted by what it is for, under the same international accounting rules for every government. Leaves out depreciation and the cost of new buildings and equipment.",
        "reference.cofog_component",
    ),
    "ontario_accounts": Basis(
        "ministry spending in the audited accounts",
        "What ministries spent in the year, from the audited Public Accounts.",
        "ontario.ministry_statements",
    ),
    "ontario_monitor": Basis(
        "the Financial Accountability Office's early count",
        "Spending by ministry and program as recorded during the year, before the audit, with the plan beside it.",
        "ontario.fao_spending",
    ),
    "ontario_estimates": Basis(
        "spending put to the legislature",
        "What ministries asked the legislature for at the start of the year, counted as in their audited accounts. Money added or "
        "moved during the year is not in it.",
    ),
    "ontario_outlook": Basis(
        "the finance ministry's forecast for the year",
        "What Ontario expects to have spent by the end of the year, interest included, as last revised. A forecast, not money spent. It "
        "takes in hospitals, school boards and colleges, which the ministries' own accounts do not.",
    ),
    "city_spending": Basis(
        "actual city spending, without depreciation",
        "What the City and its agencies spent, including the TTC, police and public housing. Leaves out depreciation and shows interest on "
        "its own, as Statistics Canada does.",
        "legislatures.fir_toronto",
        leaves_out=("Amortization",),
    ),
    "city_accounts": Basis(
        "actual city spending, with depreciation",
        "The same spending as the City files it, with the yearly wear on its buildings and equipment counted as a cost.",
        "legislatures.fir_toronto",
    ),
    "city_budget": Basis(
        "the approved operating budget",
        "What council approved for day-to-day services, not what was spent. Includes charges between divisions and money set aside "
        "for building projects.",
        "toronto.operating_budget",
        "budget",
    ),
    # --- A part of it, or another measure ---
    "city_revenue": Basis(
        "all revenue in the City's yearly accounts",
        "Everything the City and its agencies took in during the year, for services and for building projects, as filed with the Province.",
    ),
    "development_charges": Basis(
        "development charges when collected",
        "What developers paid the City in the year, less refunds. The money is set aside for building projects, and the City's yearly "
        "accounts count it as revenue only when it is used.",
    ),
    "city_capital": Basis(
        "the approved capital plan",
        "What council approved for building projects. The operating budget already contains money set aside for them.",
    ),
    "police_budget": Basis(
        "the police budget by command", "The police service only, before its own revenue."
    ),
    "all_governments": Basis(
        "all governments together, transfers counted once",
        "Federal, provincial, territorial and local governments as if they were one, by purpose, under Statistics Canada's method. Money "
        "one government sends another is counted only where it is finally spent.",
    ),
    "province_accounts": Basis(
        "provincial income and spending, Statistics Canada method",
        "The province's money in and out under international accounting rules. Leaves out depreciation.",
    ),
    "provincial_health": Basis(
        "health spending by the province, health institute's method",
        "What the provincial government pays for health, whichever ministry pays it, as counted by the Canadian Institute for "
        "Health Information. Calendar years.",
    ),
    "contracts": Basis(
        "the full value of contracts when signed",
        "The whole value agreed, with later changes, in the year of signing. It can be paid out over decades, so it is not a year's spending.",
    ),
    "central_contracts": Basis(
        "contracts above $10,000 awarded by the central buying department, as listed on CanadaBuys",
        "Awards by Public Services and Procurement Canada, mostly for other departments, each counted once in the year of award at its "
        "whole value with later changes. This is another list than the departments' own disclosure, and the two are never added together.",
    ),
    "small_contracts": Basis(
        "purchases of $10,000 or less",
        "Yearly totals per department. No suppliers are named, and the contracts above $10,000 are not in it.",
    ),
    "awards": Basis(
        "contract ceilings at award",
        "The most a contract may cost, in the year it was awarded. The amount paid is not published.",
    ),
    "grants": Basis(
        "the full value of agreements when signed",
        "The whole value agreed, in the year the agreement starts. It can be paid out over years, so it is not a year's spending.",
    ),
    "payments": Basis(
        "cash paid in the year",
        "Payments to named payees in the year, however the cost is booked in the accounts.",
    ),
    "project_costs": Basis(
        "published project cost", "The cost each project list gives for the whole life of a project."
    ),
    "public_pay": Basis(
        "pay on the disclosure list", "Salary paid in the year to people on the list. Benefits are left out."
    ),
    "pay_rates": Basis(
        "yearly rate of pay", "The rate in force, before tax. Extra pay for other duties is listed apart."
    ),
    "expenses": Basis(
        "expenses as disclosed", "Costs published under each member's or official's name or office."
    ),
    "staff_cost": Basis(
        "personnel spending per full-time equivalent",
        "All spending on an organization's own people in the year (pay, pension and benefit contributions, overtime, severance), "
        "divided by its full-time equivalents. Not an average salary.",
    ),
    "card_purchases": Basis("card purchases", "What staff bought on city purchasing cards."),
}


def _source(level, name, url, granularity, licence, caveat, basis=None, always=None):
    """``level`` is the government the source is about, or None for one that covers several.

    ``licence`` is a key of LICENCES, or None when no one publisher's terms cover it.
    ``basis`` is a key of BASES, for a source of dollar amounts. ``always`` is a caution printed
    even where a chart replaces the caveat with its own.
    """
    return {
        "level": level,
        "name": name,
        "url": url,
        "granularity": granularity,
        "licence": licence,
        "caveat": caveat,
        "basis": basis,
        "always": always,
    }


SOURCES = {
    "federal.fiscal_monitor": _source(
        "federal",
        "Statistics Canada, table 10-10-0133 (Fiscal Monitor data)",
        STATCAN + "1010013301",
        "Monthly",
        STATCAN_LICENCE,
        "Monthly figures are unaudited and differ from the audited year-end accounts, which add adjustments made after March.",
        basis="federal_costs",
    ),
    "federal.contracts": _source(
        "federal",
        "Government of Canada, Proactive Publication of Contracts",
        OPEN_CANADA + "d8f85d91-7dec-4fd1-8055-483b77225d8b",
        "Per contract over $10,000",
        OGL_CANADA,
        "{method_unknown}",
        basis="contracts",
    ),
    "federal.small_contracts": _source(
        "federal",
        "Government of Canada, contracts of $10,000 and under",
        OPEN_CANADA + "d8f85d91-7dec-4fd1-8055-483b77225d8b",
        "Yearly, per department",
        OGL_CANADA,
        "Calendar years. Purchases on acquisition cards are included.",
        basis="small_contracts",
    ),
    "federal.grants": _source(
        "federal",
        "Government of Canada, Grants and Contributions",
        OPEN_CANADA + "432527ab-7aac-45b5-81d6-7597107a7013",
        "Per agreement",
        OGL_CANADA,
        "Publication before about 2018 is incomplete.",
        basis="grants",
        always="{duplicates}",
    ),
    "canadabuys.contract_history": _source(
        "federal",
        "CanadaBuys, contract history",
        OPEN_CANADA + "4fe645a1-ffcd-40c1-9385-2c771be956a4",
        "Per contract and amendment, awarded by the central buying department",
        OGL_CANADA,
        "{central_method_unknown} Contracts of $10,000 or less are left out. {central_undated} Standing offers and supply arrangements, "
        "which set terms for later purchases, are in the figures when they carry a value, because older entries do not say "
        "which they are.",
        basis="central_contracts",
        always="{central_overlap}",
    ),
    "canadabuys.award_notices": _source(
        "federal",
        "CanadaBuys, award notices",
        OPEN_CANADA + "a1acb126-9ce8-40a9-b889-5da2b1dd20cb",
        "Per notice",
        OGL_CANADA,
        "Not used in any figure: the contract history lists the same awards, with their later changes.",
        basis="central_contracts",
    ),
    "federal.infrastructure_projects": _source(
        "federal",
        "Housing, Infrastructure and Communities Canada, project list",
        OPEN_CANADA + "beee0771-dab9-4be8-9b80-f8e8b3fdfd9d",
        "Per project",
        OGL_CANADA,
        "The cost is the part eligible for federal money, which can be less than the whole project's; the federal "
        "contribution is a share of it. No status is published: ours is read from which construction dates are filled in. "
        "No locations are published beyond the municipality. A project paid for by two programs has a row for each.",
        basis="project_costs",
    ),
    "federal.infobase_org": _source(
        "federal",
        "GC InfoBase, authorities and expenditures",
        OPEN_CANADA + "a35cf382-690c-4221-a971-cf0fd189a46f",
        "Yearly, per department",
        OGL_CANADA,
        None,
        basis="federal_departments",
    ),
    "federal.infobase_object": _source(
        "federal",
        "GC InfoBase, expenditures by standard object",
        OPEN_CANADA + "a35cf382-690c-4221-a971-cf0fd189a46f",
        "Yearly, per expense type",
        OGL_CANADA,
        "The same dollars as the department figures, sorted by type of expense.",
        basis="federal_departments",
    ),
    "federal.infobase_staff": _source(
        "federal",
        "GC InfoBase, full-time equivalents by program",
        OPEN_CANADA + "a35cf382-690c-4221-a971-cf0fd189a46f",
        "Yearly, per program",
        OGL_CANADA,
        "Two people who each work half the time are one full-time equivalent, so this is not a head count. National Defence "
        "includes the military.",
    ),
    "public_accounts.standard_objects": _source(
        "federal",
        "Public Accounts of Canada, expenditures by standard object",
        OPEN_CANADA + "9c4bcc95-bd73-4476-b86f-03553d489a45",
        "Yearly, per expense type",
        OGL_CANADA,
        "Used for 2002-03 to 2010-11 only. From 2011-12 the same dollars come from GC InfoBase.",
        basis="federal_departments",
    ),
    "public_accounts.transfer_payments": _source(
        "federal",
        "Public Accounts of Canada, transfer payments",
        OPEN_CANADA + "69bdc3eb-e919-4854-bc52-a435a3e19092",
        "Yearly, per program and recipient",
        OGL_CANADA,
        "Payments under $100,000 are one line per program. Before 2009-10 those small payments are not listed at all.",
        basis="payments",
    ),
    "public_accounts.professional_services": _source(
        "federal",
        "Public Accounts of Canada, professional and special services",
        OPEN_CANADA + "ac597ff8-ee13-48c3-b315-42e528090af2",
        "Yearly, per department and supplier",
        OGL_CANADA,
        "Payments under $100,000 are one line per department. Before 2009-10 those small payments are not listed at all.",
        basis="payments",
    ),
    "federal.infobase_program": _source(
        "federal",
        "GC InfoBase, spending by program",
        OPEN_CANADA + "a35cf382-690c-4221-a971-cf0fd189a46f",
        "Yearly, per program",
        OGL_CANADA,
        None,
        basis="federal_programs",
    ),
    "parliament.bills": _source(
        "federal",
        "Parliament of Canada, LEGISinfo",
        "https://www.parl.ca/legisinfo/en/bills",
        "Per bill",
        PARLIAMENT_NOTICE,
        None,
    ),
    "parliament.votes": _source(
        "federal",
        "House of Commons, recorded votes",
        "https://www.ourcommons.ca/members/en/votes",
        "Per vote",
        COMMONS_PERMISSION,
        "Only recorded votes. Many decisions pass on a voice vote and leave no individual record.",
    ),
    "parliament.ballots": _source(
        "federal",
        "House of Commons, how each member voted",
        "https://www.ourcommons.ca/members/en/votes",
        "Per member and vote",
        COMMONS_PERMISSION,
        "The House does not list who was absent.",
    ),
    "parliament.commons_expenses": _source(
        "federal",
        "House of Commons, Members' Expenditures",
        "https://www.ourcommons.ca/ProactiveDisclosure/en/members",
        "Quarterly, per member",
        COMMONS_OPEN_DATA,
        "“Salaries” in this source pays each member's employees, not the member.",
        basis="expenses",
    ),
    "parliament.travel_expenses": _source(
        "federal",
        "Government of Canada, proactive disclosure of travel",
        OPEN_CANADA + "009f9a49-c2d9-4d29-a6d4-1a228da335ce",
        "Per trip",
        OGL_CANADA,
        "Reported travel jumps around 2016–17 for reasons we do not know, partly because more organizations report. Do not read it as growth. "
        "Roles are our best reading of job titles.",
        basis="expenses",
    ),
    "parliament.hospitality_expenses": _source(
        "federal",
        "Government of Canada, proactive disclosure of hospitality",
        OPEN_CANADA + "b9f51ef4-4605-4ef2-8231-62a2edda1b54",
        "Per event",
        OGL_CANADA,
        "The number of organizations reporting has grown over the years. Roles are our best reading of job titles.",
        basis="expenses",
    ),
    "legislatures.politician_pay_history": _source(
        None,
        "Library of Parliament, indemnities, salaries and allowances",
        "https://lop.parl.ca/en/parlinfo/people/indemnities",
        "Per rate",
        LIBRARY_NOTICE,
        None,
        basis="pay_rates",
    ),
    "parliament.politician_pay": _source(
        "federal",
        "Pay rates checked by hand",
        "https://www.ourcommons.ca/boie/en/by-laws-and-policies/mas/allowance-and-additional-salaries",
        "Per role",
        None,
        "Only rates confirmed on an official page are listed. Each row links to its page.",
        basis="pay_rates",
    ),
    "ontario.fao_spending": _source(
        "ontario",
        "Financial Accountability Office of Ontario, Expenditure Monitor",
        "https://fao-on.org/en/reports/?series=expenditure-monitor",
        "Quarterly, per ministry and program",
        FAO_NOTICE,
        None,
        basis="ontario_monitor",
    ),
    "ontario.estimates": _source(
        "ontario",
        "Ontario, Expenditure Estimates",
        "https://www.ontario.ca/page/expenditure-estimates",
        "Yearly, per ministry and program",
        ONTARIO_COPYRIGHT,
        "Amounts asked for in the Estimates of each year. Supplementary Estimates, asked for during a year, are not in it.",
        basis="ontario_estimates",
    ),
    "ontario.quarterly_finances": _source(
        "ontario",
        "Ontario, Quarterly Finances",
        "https://www.ontario.ca/page/ontario-quarterly-finances",
        "Yearly forecast per ministry, revised each quarter",
        ONTARIO_COPYRIGHT,
        "The newest edition of each year. A plan is restated when ministries or accounting rules change during the year.",
        basis="ontario_outlook",
    ),
    "ontario.public_salaries": _source(
        "ontario",
        "Ontario, Public Sector Salary Disclosure",
        "https://www.ontario.ca/page/public-sector-salary-disclosure",
        "Yearly, per person",
        SALARY_ACT,
        "Lists people paid $100,000 or more. That line has not moved since 1996, so inflation alone adds names each year.",
        basis="public_pay",
    ),
    "ontario.ontario_builds": _source(
        "ontario",
        "Ontario Builds: key infrastructure projects",
        "https://data.ontario.ca/dataset/ontario-builds-key-infrastructure-projects",
        "Per project",
        OGL_ONTARIO,
        "Ontario's own share of each project's cost is not published.",
        basis="project_costs",
    ),
    "ontario.cihi_health": _source(
        "ontario",
        "Canadian Institute for Health Information, National Health Expenditure Trends",
        "https://www.cihi.ca/en/national-health-expenditure-trends",
        "Yearly, per use of funds",
        CIHI_TERMS,
        "The newest years are the institute's forecasts.",
        basis="provincial_health",
    ),
    "ontario.payments": _source(
        "ontario",
        "Public Accounts of Ontario, Detailed Schedule of Payments",
        "https://data.ontario.ca/dataset/public-accounts-detailed-schedule-of-payments",
        "Yearly, per payee",
        ONTARIO_TERMS,
        "Payees below a yearly threshold are not named.",
        basis="payments",
    ),
    "ontario.ministry_statements": _source(
        "ontario",
        "Public Accounts of Ontario, Ministry Statements and Schedules",
        "https://data.ontario.ca/dataset/public-accounts-ministry-statements-and-schedules",
        "Yearly, per ministry and program",
        ONTARIO_TERMS,
        "Ministries are renamed and merged often, so follow one across years with care.",
        basis="ontario_accounts",
    ),
    "legislatures.ontario_pay_rules": _source(
        "ontario",
        "Ontario, Legislative Assembly Act and Executive Council Act",
        "https://www.ontario.ca/laws/statute/90l10",
        "Per position",
        ONTARIO_LAW,
        "The law sets percentages, not dollars, and we found no published table of the resulting amounts.",
    ),
    "legislatures.fir_toronto": _source(
        "toronto",
        "Ontario municipal affairs ministry, Financial Information Return (Toronto)",
        "https://efis.fma.csc.gov.on.ca/fir/",
        "Yearly, per service",
        OGL_ONTARIO,
        "The newest return may still be revised.",
        basis="city_spending",
    ),
    "toronto.fir_return": _source(
        "toronto",
        "City of Toronto, revenues and expenses in its yearly return",
        OPEN_TORONTO + "revenues-and-expenses/",
        "Yearly, per line of the return",
        OGL_TORONTO,
        "The City's own copy of its return to the Province, used here only to check the Province's: the totals agree.",
        basis="city_revenue",
    ),
    "toronto.development_charges": _source(
        "toronto",
        "City of Toronto, development charge revenues",
        OPEN_TORONTO + "development-charge-revenues/",
        "Monthly",
        OGL_TORONTO,
        "The City notes that amounts can be adjusted during the year.",
        basis="development_charges",
    ),
    "legislatures.ola_bills": _source(
        "ontario",
        "Legislative Assembly of Ontario, bills",
        "https://www.ola.org/en/legislative-business/bills/all",
        "Per bill",
        OLA_TERMS,
        "The type of bill is worked out from its sponsor.",
    ),
    "legislatures.ola_votes": _source(
        "ontario",
        "Legislative Assembly of Ontario, recorded votes",
        "https://www.ola.org/en/legislative-business/house-documents/parliament-44/session-1",
        "Per vote",
        OLA_TERMS,
        "Voice votes leave no record, and absent members are not listed. Parties come from the members' pages.",
    ),
    "legislatures.ola_members": _source(
        "ontario",
        "Legislative Assembly of Ontario, member pages",
        "https://www.ola.org/en/members/parliament-44",
        "Per member and party",
        OLA_TERMS,
        "Gives each member's party and riding with dates, so a member who changed party is counted under the party held on the day.",
    ),
    "legislatures.mpp_expenses": _source(
        "ontario",
        "Legislative Assembly of Ontario, members' expense disclosure",
        "https://www.ola.org/en/members/expense-disclosure",
        "Per claim",
        OLA_TERMS,
        "Travel, lodging, meals and hospitality only. Office budgets and staff pay are not published. "
        "Repayments are negative.",
        basis="expenses",
    ),
    "legislatures.senate_expenses": _source(
        "federal",
        "Senate of Canada, proactive disclosure",
        "https://sencanada.ca/en/proactive/summary/",
        "Quarterly, per senator",
        SENATE_TERMS,
        "Travel, hospitality and office costs. Senators' staff pay is not included.",
        basis="expenses",
    ),
    "toronto.operating_budget": _source(
        "toronto",
        "City of Toronto, approved operating budget",
        OPEN_TORONTO + "budget-operating-budget-program-summary-by-expenditure-category/",
        "Yearly, per division",
        OGL_TORONTO,
        None,
        basis="city_budget",
    ),
    "toronto.capital_budget": _source(
        "toronto",
        "City of Toronto, ten-year capital plan by ward",
        OPEN_TORONTO + "budget-capital-budget-plan-by-ward-10-yr-approved/",
        "Yearly, per project",
        OGL_TORONTO,
        "{city_wide}",
        basis="city_capital",
    ),
    "toronto.police_budget": _source(
        "toronto",
        "Toronto Police Service, budget by command",
        OPEN_TORONTO + "toronto-police-budget-by-command/",
        "Yearly, per command",
        OGL_TORONTO,
        None,
        basis="police_budget",
    ),
    "toronto.consulting": _source(
        "toronto",
        "City of Toronto, consulting services expenditures",
        OPEN_TORONTO + "consulting-services-expenditures/",
        "Yearly, per contract",
        OGL_TORONTO,
        "The 2016 sheet prints a total of $11.1 million but its rows add to $31.9 million, which is used here.",
        basis="payments",
    ),
    "toronto.awarded_contracts": _source(
        "toronto",
        "City of Toronto, awarded contracts",
        OPEN_TORONTO + "tobids-awarded-contracts/",
        "Per award",
        OGL_TORONTO,
        None,
        basis="awards",
    ),
    "toronto.non_competitive_contracts": _source(
        "toronto",
        "City of Toronto, non-competitive contracts",
        OPEN_TORONTO + "tobids-non-competitive-contracts/",
        "Per contract",
        OGL_TORONTO,
        "Published separately from competitive awards, with the City's stated reason.",
        basis="awards",
    ),
    "toronto.community_grants": _source(
        "toronto",
        "City of Toronto, community grants",
        OPEN_TORONTO + "community-grants-allocations/",
        "Per grant and year",
        OGL_TORONTO,
        "In 2019 the amounts for two school food charities look swapped at the source.",
        basis="grants",
    ),
    "toronto.pcards": _source(
        "toronto",
        "City of Toronto, purchasing-card transactions",
        OPEN_TORONTO + "pcard-expenditures/",
        "Per purchase",
        OGL_TORONTO,
        "Purchases by city staff. Cardholders are not named.",
        basis="card_purchases",
    ),
    "toronto.council_votes": _source(
        "toronto",
        "City of Toronto, council voting record",
        OPEN_TORONTO + "members-of-toronto-city-council-voting-record/",
        "Per member and vote",
        OGL_TORONTO,
        "{undated}",
    ),
    "toronto.office_expenses": _source(
        "toronto",
        "City of Toronto, councillor office expenses",
        OPEN_TORONTO + "councillors-constituency-services-office-expense-reporting/",
        "Yearly, per member and type",
        OGL_TORONTO,
        "The 2013 file does not name councillors.",
        basis="expenses",
    ),
    "toronto.council_travel": _source(
        "toronto",
        "City of Toronto, council business travel",
        OPEN_TORONTO + "council-business-travel-expenses/",
        "Yearly, per member",
        OGL_TORONTO,
        None,
        basis="expenses",
    ),
    "reference.cofog_component": _source(
        None,
        "Statistics Canada, table 10-10-0024 (spending by function)",
        STATCAN + "1010002401",
        "Yearly, per function",
        STATCAN_LICENCE,
        "Transport is inside “Economy and jobs” because Ontario's share is not published separately.",
        basis="purpose",
    ),
    "reference.cofog_consolidated": _source(
        None,
        "Statistics Canada, table 10-10-0005 (consolidated spending by function)",
        STATCAN + "1010000501",
        "Yearly, per function",
        STATCAN_LICENCE,
        "Leaves out the Canada and Quebec Pension Plans and government businesses such as power companies.",
        basis="all_governments",
    ),
    "reference.provincial_finance": _source(
        None,
        "Statistics Canada, table 10-10-0017 (provincial finances)",
        STATCAN + "1010001701",
        "Yearly",
        STATCAN_LICENCE,
        None,
        basis="province_accounts",
    ),
    "reference.cpi": _source(
        None,
        "Statistics Canada, table 18-10-0004 (consumer prices)",
        STATCAN + "1810000401",
        "Monthly",
        STATCAN_LICENCE,
        "The Toronto index covers the metropolitan area.",
    ),
    "reference.population": _source(
        None,
        "Statistics Canada, table 17-10-0009 (population)",
        STATCAN + "1710000901",
        "Quarterly",
        STATCAN_LICENCE,
        None,
    ),
    "reference.population_toronto": _source(
        None,
        "Statistics Canada, table 17-10-0155 (municipal population)",
        STATCAN + "1710015501",
        "Yearly",
        STATCAN_LICENCE,
        "Covers the City of Toronto only, not the metropolitan area.",
    ),
    "accountability.parlinfo": _source(
        "federal",
        "Library of Parliament, ParlInfo",
        "https://lop.parl.ca/en/parlinfo",
        "Per person and period in office",
        LIBRARY_NOTICE,
        "Which minister answers for which department is our reading, kept in a list in this project's code.",
    ),
    "accountability.ola_members": _source(
        "ontario",
        "Legislative Assembly of Ontario, pages of past and present members",
        "https://www.ola.org/en/members/parliament-44",
        "Per person and period in office",
        OLA_TERMS,
        None,
    ),
    "accountability.toronto_mayors": _source(
        "toronto",
        "City of Toronto, mayors and council terms",
        "https://www.toronto.ca/explore-enjoy/history-art-culture/mayors-councillors-reeves-chairmen/mayor-reeve-chairman/",
        "Per term",
        TORONTO_COPYRIGHT,
        "Dates were checked by hand on City news releases and in the Municipal Elections Act.",
    ),
}
