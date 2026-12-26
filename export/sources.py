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
ELECTIONS_CANADA_NOTICE = "Elections Canada, Important Notices"
ELECTIONS_ONTARIO_TERMS = "Elections Ontario, terms of use"
ETHICS_NOTICE = "Conflict of Interest and Ethics Commissioner, Important Notices"
INTEGRITY_NOTICE = "© Office of the Integrity Commissioner of Ontario, no terms given"
LOBBYING_LICENCE = "Commissioner of Lobbying of Canada, Open Data Licence Agreement"
CANADA_CA_TERMS = "Canada.ca Terms and Conditions"
BANK_TERMS = "Bank of Canada, Terms of Use"
METROLINX_TERMS = "Metrolinx, Website Terms and Conditions of Use"
TTC_TERMS = "Toronto Transit Commission, Web Site Terms and Conditions of Use"
ONTARIO_HEALTH_TERMS = "Ontario Health, Website Terms of Use"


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
    ELECTIONS_CANADA_NOTICE: Licence(
        "https://www.elections.ca/content.aspx?section=pri&document=index&lang=e",
        "Non-commercial reproduction is free if accurate, with the title and author named and a statement that it is a copy of the version "
        "at the linked address. Commercial reproduction needs permission. Open Canada lists the same files under the Open Government "
        "Licence – Canada.",
    ),
    ELECTIONS_ONTARIO_TERMS: Licence(
        "https://www.elections.on.ca/en/terms-of-use.html",
        "Personal use only. Copying data with scripts, and republishing without written consent, are not allowed.",
    ),
    ETHICS_NOTICE: Licence(
        "https://www.ethicscanada.ca/en/important-notices",
        "Non-commercial copying is free if accurate, with the Commissioner's Office named as the source, and not shown as official or "
        "endorsed. Commercial redistribution needs written permission.",
    ),
    INTEGRITY_NOTICE: Licence(
        "https://www.oico.on.ca/en/policies",
        "The office's sites carry this copyright notice. We found no terms of use on them.",
    ),
    LOBBYING_LICENCE: Licence(
        "https://lobbycanada.gc.ca/en/open-data/open-data-licence-agreement/",
        "The Commissioner's own licence for open data, by which Open Canada lists the registry's files. Its text has not been read here: "
        "the site refuses our requests.",
        read=False,
        checked="2026-12-25",
    ),
    CANADA_CA_TERMS: Licence(
        "https://www.canada.ca/en/transparency/terms.html",
        "Non-commercial reproduction is free if accurate, with the complete title and the author named and a statement that it is a copy "
        "of the version at the linked address. Commercial reproduction needs written permission.",
        checked="2026-12-25",
    ),
    BANK_TERMS: Licence(
        "https://www.bankofcanada.ca/terms/",
        "Free to use, copy and pass on if the Bank is named as the source and changes are stated. No suggestion of endorsement. Content "
        "sold or in a paid service must say that it is free on the Bank's site.",
        "Source: Bank of Canada. Yearly averages were worked out by this site.",
        checked="2026-12-25",
    ),
    METROLINX_TERMS: Licence(
        "https://www.metrolinx.com/en/terms-and-conditions",
        "Nothing on the site may be copied, downloaded, extracted, compiled or republished without Metrolinx's prior written consent.",
        checked="2026-12-25",
    ),
    TTC_TERMS: Licence(
        "https://www.ttc.ca/transparency-and-accountability/policies/web-site-terms-and-conditions-of-use",
        "A copy may be made for personal and non-commercial use. Republishing any substantial part, or showing any of it on another "
        "website, needs prior written permission. The source must be named.",
        checked="2026-12-25",
    ),
    ONTARIO_HEALTH_TERMS: Licence(
        "https://www.ontariohealth.ca/terms-conditions.html",
        "Any use or copy other than for personal use needs Ontario Health's prior authorization in writing.",
        checked="2026-12-25",
    ),
}


@dataclass(frozen=True)
class ConsentNeeded:
    """A publisher whose terms ask for written consent before its data is reused, and what we have of it.

    What is held is not decided here but in sources.yaml and consents.yaml: see export/held.py.
    """

    publisher: str
    level: str
    what: str
    needs: str  # what the consent has to allow
    licence: str  # a key of LICENCES
    datasets: tuple[str, ...]  # as in sources.yaml: "<spider>/<name>", or "<spider>" for all of one
    sources: tuple[str, ...] = ()  # keys of SOURCES, for what is loaded


CONSENT_NEEDED = (
    ConsentNeeded(
        "Elections Ontario",
        "ontario",
        "Political contributions in Ontario since 2014",
        "Written consent to copy the two contribution files by script and to publish totals from them, without donors' names.",
        ELECTIONS_ONTARIO_TERMS,
        ("elections_ontario",),
        ("donations.elections_ontario",),
    ),
    ConsentNeeded(
        "Metrolinx",
        "ontario",
        "Annual reports, business plans, financial statements and board reports on projects",
        "Written consent to download these reports and to publish figures from them.",
        METROLINX_TERMS,
        ("reports/metrolinx_reports", "reports/metrolinx_board"),
    ),
    ConsentNeeded(
        "Toronto Transit Commission",
        "toronto",
        "Chief executive's reports, budgets, project updates, annual reports and operating statistics",
        "Written permission to show figures from these reports and pages on another website.",
        TTC_TERMS,
        (
            "reports/ttc_ceo_reports",
            "reports/ttc_annual_reports",
            "reports/ttc_plans_and_ridership",
            "reports/ttc_operating_statistics",
            "reports/ttc_board",
        ),
        ("transit_reports.ttc_operating_statistics",),
    ),
    ConsentNeeded(
        "Ontario Health",
        "ontario",
        "Time spent in emergency departments, by hospital",
        "Written authorization to copy the waiting times and to publish them with the hospitals named.",
        ONTARIO_HEALTH_TERMS,
        ("reports/ontario_health_emergency",),
        ("wait_times.emergency",),
    ),
)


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
        "all federal costs, unaudited monthly accounts before year-end changes",
        "Every cost in the month it arises, including Employment Insurance, benefits paid through the tax system and all interest. "
        "Not final: what is added after March, once the year is closed, is only in the audited accounts.",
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
    "developer_benefits": Basis(
        "what developers agreed to give for extra height or density",
        "Money, and the City's value of things to be built or kept, promised in return for a larger building than the rules allow. Paid or "
        "built later, and not a year's revenue.",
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
    "ministry_claims": Basis(
        "travel, meals and hospitality paid by Ontario’s ministries",
        "Claims of ministers, parliamentary assistants, their staff and senior public servants, each at its cost. What the legislature "
        "pays its members for their work as members is not in it.",
    ),
    "major_transfers": Basis(
        "major federal transfers, finance ministry's table",
        "What Ottawa owes each province under the law for the year, or expects to. One-time additions are left out. Federal money that "
        "each province counts again when it spends it.",
    ),
    "health_institutions": Basis(
        "income and costs of hospitals and other health institutions",
        "The books of all such institutions in Ontario together, under Statistics Canada's method, with depreciation. Most of the money "
        "is the province's own health spending, seen by those who receive it.",
    ),
    "care_homes": Basis(
        "income and costs of nursing and residential care homes",
        "What the homes took in and spent, including what residents paid themselves. Not a measure of public spending.",
    ),
    "transit_accounts": Basis(
        "transit in the municipality's yearly return",
        "What running transit cost, what riders paid, and what each government gave, as each municipality files them with the Province. "
        "Toronto's costs are part of the City's actual spending, not on top of it.",
    ),
    "transit_fares": Basis(
        "fares and other income of transit agencies",
        "What transit agencies took in from riders and other business in the month. Subsidies are left out, so this is not public "
        "spending.",
    ),
    "highway_ranges": Basis(
        "expected cost of highway work, as a range",
        "The range the ministry gives for each highway contract, planned or under way. A forecast for the whole contract, not a year's "
        "spending, and too rough to add up to one figure.",
    ),
    # --- Not public money, or not money at all ---
    "fund_allocations": Basis(
        "money a federal fund sets aside for each city",
        "What each recipient may get, announced ahead. It is not spending: a city counts it as income when it uses it, and Ottawa counts it among its "
        "transfers when it pays. So it is already in both governments' accounts, and is never added to either.",
    ),
    "donations": Basis(
        "political contributions received",
        "Private money, and the value of goods and services, given to parties, riding associations, candidates and contestants. Not "
        "public spending, and never added to it. Money a party hands on to a contestant is counted once.",
    ),
    "staff_cost": Basis(
        "personnel spending per full-time equivalent",
        "All spending on an organization's own people in the year (pay, pension and benefit contributions, overtime, severance), "
        "divided by its full-time equivalents. Not an average salary.",
    ),
    "card_purchases": Basis("card purchases", "What staff bought on city purchasing cards."),
    # --- Whole governments' finances and money outside departments' spending (core.finances) ---
    "audited_accounts": Basis(
        "the government's audited accounts, as the federal finance ministry sets them side by side",
        "Revenue, costs, interest and debt of the whole government at the end of the fiscal year, Employment Insurance and benefits paid "
        "through the tax system included.",
        # Lines of core.finances: export/queries/basis_accounts.sql adds them up.
        "government_finances.reference_tables",
    ),
    "statistics_accounts": Basis(
        "government income and costs, Statistics Canada method",
        "Every government counted by the same international rules, with depreciation as a cost. Totals differ from each government's own "
        "accounts.",
    ),
    "federal_debt": Basis(
        "federal debt at the end of the month",
        "What the federal government owes and owns, unaudited, as in the Fiscal Monitor.",
    ),
    "pension_plan": Basis(
        "the Canada Pension Plan's own books",
        "Contributions, benefits and investments of the plan. Its money is kept apart from the government's and is not federal spending.",
    ),
    "employment_insurance": Basis(
        "the Employment Insurance account",
        "Premiums paid by workers and employers, and benefits and costs charged to the account. It is part of the government's total "
        "costs, but not of the department spending approved by Parliament.",
    ),
    "tax_expenditures": Basis(
        "estimated cost of a tax measure",
        "The tax the government would have collected without the measure, if nothing else changed. Each one is estimated alone, so they "
        "cannot be added up, and none is spending.",
    ),
    "parliament_votes": Basis(
        "what Parliament was asked to approve",
        "Amounts in the Estimates at the time they were tabled. A plan, not money spent.",
    ),
    "enterprise_results": Basis(
        "the books of government businesses",
        "Income, costs, assets and debts of companies that a government owns. Only what they pay to their owner, or get from it, is public "
        "money.",
    ),
    "money_given_up": Basis(
        "debts written off, forgiven or waived",
        "Money owed to the government that it stopped collecting, or gave up, in the year. Not a payment, and most of it is not new: "
        "the debt can be many years old.",
    ),
    "losses": Basis(
        "losses reported in the year",
        "Public money and property lost through theft, fraud, damage or accident, in the year each loss was first reported. Part of it "
        "is recovered later.",
    ),
    "settlements": Basis(
        "claims, court awards and goodwill payments",
        "What was paid in the year to settle claims against the government. It is already inside the departments' spending.",
    ),
    "taxes_receivable": Basis(
        "taxes owed at the end of the year",
        "Taxes assessed but not paid on March 31, by how long they have been owed.",
    ),
    "travel_totals": Basis(
        "travel, hospitality and conference costs reported by each organization",
        "Yearly totals of the organizations that report here. Already inside their spending.",
    ),
    "ontario_consolidated": Basis(
        "the Province's consolidated audited accounts",
        "Everything the Province answers for, with hospitals, school boards and colleges, which the ministries' own accounts leave out.",
    ),
    "school_boards": Basis(
        "the school boards' own accounts",
        "What the boards took in and spent. Most of the money is the Province's grants and the education property tax.",
    ),
    "universities": Basis(
        "the universities' own income",
        "Everything universities took in, from governments, students, donors and investments. Only the governments' part is public spending.",
    ),
    "property_tax": Basis(
        "property tax billed for the year",
        "What owners were billed, for the City and for the school boards, before write-offs and changes to past years. The City's part is in "
        "its revenue; the school boards' part never is.",
    ),
    "city_balances": Basis(
        "what the City holds and owes at year end",
        "Reserves and long-term debt on December 31, as filed with the Province.",
    ),
    # Read out of documents by the package analysis/, never typed or added up.
    "model_read": Basis(
        "what a language model read in published PDFs",
        "A language model read the document and gave each record with its page and a quote, and a program checked that the quote is on "
        "that page. The model can still have misunderstood it: check the original. Amounts repeat figures of other sources, so they are "
        "never added to spending, or to each other.",
    ),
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
        "{method_unknown} {no_name_federal_contracts}",
        basis="contracts",
        always="{possible_duplicate_contracts_federal}",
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
        "Publication before about 2018 is incomplete. {no_name_federal_grants} {programs_read}",
        basis="grants",
        always="{possible_duplicate_grants}",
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
        "Payments under $100,000 are one line per program. Before 2009-10 those small payments are not listed at all. "
        "{no_name_public_accounts_transfer_payments}",
        basis="payments",
    ),
    "public_accounts.professional_services": _source(
        "federal",
        "Public Accounts of Canada, professional and special services",
        OPEN_CANADA + "ac597ff8-ee13-48c3-b315-42e528090af2",
        "Yearly, per department and supplier",
        OGL_CANADA,
        "Payments under $100,000 are one line per department. Before 2009-10 those small payments are not listed at all. "
        "{no_name_public_accounts_professional_services}",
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
    "parliament.commons_expense_details": _source(
        "federal",
        "House of Commons, Members' Expenditures: travel, hospitality and contract reports",
        "https://www.ourcommons.ca/ProactiveDisclosure/en/members",
        "Per claim or invoice",
        COMMONS_OPEN_DATA,
        "The lines behind members' quarterly totals, not money on top of them. {purchases_gap} Suppliers are named only where the name "
        "shows a company or public body; others may be private people. How a line is sorted is our reading of its published purpose.",
        basis="expenses",
        always="An expense within the rules is part of the job. The size of one says nothing about its use.",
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
        "Payees below a yearly threshold are not named. {no_name_ontario_payments}",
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
    "legislatures.senate_expense_details": _source(
        "federal",
        "Senate of Canada, proactive disclosure: travel and hospitality reports",
        "https://sencanada.ca/en/proactive/summary/",
        "Per trip or event",
        SENATE_TERMS,
        "{senate_gap} How a line is sorted is our reading of its published purpose.",
        basis="expenses",
        always="An expense within the rules is part of the job. The size of one says nothing about its use.",
    ),
    "legislatures.senate_contracts": _source(
        "federal",
        "Senate of Canada, proactive disclosure: contracts",
        "https://sencanada.ca/en/proactive/summary/",
        "Per contract and quarter in which it was signed or changed",
        SENATE_TERMS,
        "Each contract is shown once, as last listed. Suppliers are named only where the name shows a company or public body; others may "
        "be private people.",
        basis="contracts",
    ),
    "donations.elections_canada": _source(
        "federal",
        "Elections Canada, contributions to political entities",
        "https://www.elections.ca/content.aspx?section=fin&dir=oda&document=index&lang=e",
        "Per contribution; small ones as one total per return",
        ELECTIONS_CANADA_NOTICE,
        "Each return is taken as Elections Canada reviewed it, or as filed until then, and the newest year of the parties from their "
        "quarterly returns. Contributions too small to be listed by name are one total. Donors' names are not shown on this site. "
        "The law on who may give, and how much, changed in 2004 and 2007. The sums can differ a little from the parties' audited statements, "
        "which are not loaded.",
        basis="donations",
        always="A contribution does not show why it was given, or that anything was done in return.",
    ),
    "donations.elections_ontario": _source(
        "ontario",
        "Elections Ontario, contributions",
        "https://finances.elections.on.ca/en/finances-overview",
        "Per contribution of a donor who gave more than $100",
        ELECTIONS_ONTARIO_TERMS,
        "Leaves out donors who gave $100 or less in all, so it is below the parties' own totals. The kind of donor is not published. "
        "Donors' names are not shown on this site.",
        basis="donations",
        always="A contribution does not show why it was given, or that anything was done in return.",
    ),
    "donations.toronto": _source(
        "toronto",
        "City of Toronto, election campaign contributions",
        OPEN_TORONTO + "elections-campaign-contributions/",
        "Per contribution, 2018 election only",
        OGL_TORONTO,
        "The City says that it lists contributions of $100 or more, though some smaller ones are there too. Donors' names are not shown on "
        "this site. The sums are those the City prints for each office, before the little that was given back.",
        basis="donations",
        always="A contribution does not show why it was given, or that anything was done in return.",
    ),
    "lobbying.federal": _source(
        "federal",
        "Commissioner of Lobbying of Canada, registry of lobbyists",
        "https://lobbycanada.gc.ca/en/open-data/",
        "Per registration, and per official named in a monthly communication report",
        LOBBYING_LICENCE,
        "As lobbyists reported it. A registration counts once, at its newest version; a report that a later one replaced is left out. Only "
        "contacts that were arranged in advance and spoken have to be reported. Saved by hand, so it can be older than the registry.",
        always="A contact does not show what was said, or what came of it. Lobbying is legal, and reporting it is what the rules ask for.",
    ),
    "lobbying.ontario": _source(
        "ontario",
        "Office of the Integrity Commissioner of Ontario, lobbyists registry",
        "https://lobbyist.oico.on.ca/Pages/Public/PublicSearch/Default.aspx",
        "Per active registration",
        INTEGRITY_NOTICE,
        "{lobbying_ontario_read} Ended registrations are not included. Ontario does not publish meetings or their dates.",
        always="A registration says whom someone means to contact, and about what. It does not show that they met, or what came of it.",
    ),
    "lobbying.toronto": _source(
        "toronto",
        "City of Toronto, lobbyist registry",
        OPEN_TORONTO + "lobbyist-registry/",
        "Per registration, and per contact with a public office-holder",
        OGL_TORONTO,
        "As lobbyists reported it. One office-holder contacted on one day about one registration counts once, however many lobbyists took "
        "part; the registrar's yearly reports count each lobbyist, so their numbers are higher. E-mails count like meetings.",
        always="A contact does not show what was said, or what came of it. Lobbying is legal, and reporting it is what the rules ask for.",
    ),
    "disclosures.federal_ethics": _source(
        "federal",
        "Conflict of Interest and Ethics Commissioner, public registry",
        "https://www.ethicscanada.ca/en/public-registry",
        "Per declaration, order or penalty",
        ETHICS_NOTICE,
        "Gifts and sponsored travel are published without a dollar value. Declarations about private assets, debts and family are not "
        "shown on this site.",
        always="Declaring a gift, a trip or a recusal is what the rules ask for, not a sign of wrongdoing.",
    ),
    "disclosures.ontario_expenses": _source(
        "ontario",
        "Ontario.ca, travel, meal and hospitality expenses",
        "https://www.ontario.ca/page/travel-meal-and-hospitality-expenses",
        "Per claim",
        ONTARIO_TERMS,
        "Ministers, parliamentary assistants, their staff and senior public servants. Provincial agencies publish theirs on their own "
        "sites. Separate from members' expenses at the legislature.",
        basis="ministry_claims",
        always="Travel is part of these jobs. A minister for the north or for trade travels more than others.",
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
        "The 2016 sheet prints a total of $11.1 million but its rows add to $31.9 million, which is used here. "
        "{no_name_toronto_consulting}",
        basis="payments",
    ),
    "toronto.awarded_contracts": _source(
        "toronto",
        "City of Toronto, awarded contracts",
        OPEN_TORONTO + "tobids-awarded-contracts/",
        "Per award",
        OGL_TORONTO,
        "{no_name_toronto_awarded_contracts}",
        basis="awards",
        always="{possible_duplicate_contracts_toronto}",
    ),
    "toronto.non_competitive_contracts": _source(
        "toronto",
        "City of Toronto, non-competitive contracts",
        OPEN_TORONTO + "tobids-non-competitive-contracts/",
        "Per contract",
        OGL_TORONTO,
        "Published separately from competitive awards, with the City's stated reason. {no_name_toronto_non_competitive_contracts}",
        basis="awards",
    ),
    "toronto.community_grants": _source(
        "toronto",
        "City of Toronto, community grants",
        OPEN_TORONTO + "community-grants-allocations/",
        "Per grant and year",
        OGL_TORONTO,
        "In 2019 the amounts for two school food charities look swapped at the source. {no_name_toronto_community_grants}",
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
    "toronto.section_37": _source(
        "toronto",
        "City of Toronto, benefits secured under section 37 of the Planning Act",
        OPEN_TORONTO + "section-37/",
        "Per by-law, with its ward",
        OGL_TORONTO,
        "Not used in any figure yet. Some entries give no value, or list benefits that have none.",
        basis="developer_benefits",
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
    "apis.interest_rates": _source(
        None,
        "Bank of Canada, interest rates",
        "https://www.bankofcanada.ca/rates/",
        "Monthly",
        BANK_TERMS,
        "What new borrowing would cost in that month. A government pays the rates of the years in which it borrowed, so its own interest "
        "follows these with a delay.",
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
    "transport.transit_trips": _source(
        None,
        "Statistics Canada, tables 23-10-0251 and 23-10-0307 (transit trips)",
        STATCAN + "2310030701",
        "Monthly, for Canada and for large agencies",
        STATCAN_LICENCE,
        "Metrolinx is GO Transit and the airport train. The figures for single agencies start in 2023.",
    ),
    "transport.transit_fares": _source(
        None,
        "Statistics Canada, tables 23-10-0251, 23-10-0307 and 23-10-0078 (transit revenue)",
        STATCAN + "2310025101",
        "Monthly, for Canada and for large agencies",
        STATCAN_LICENCE,
        "The TTC's revenue is not published here. The table for the years before 2017 covers other companies, so the two are not one line.",
        basis="transit_fares",
    ),
    "transport.municipal_transit": _source(
        "toronto",
        "Ontario municipal affairs ministry, Financial Information Return (transit lines)",
        "https://efis.fma.csc.gov.on.ca/fir/",
        "Yearly, per municipality",
        OGL_ONTARIO,
        "What transit earns from advertising and rent is not in the fares. The newest return may still be revised.",
        basis="transit_accounts",
        always="Transit for people with disabilities is on a line of its own in some years and inside the total in others.",
    ),
    "transport.ttc_ridership": _source(
        "toronto",
        "Toronto Transit Commission, analysis of ridership 1985 to 2019",
        OPEN_TORONTO + "ttc-ridership-analysis/",
        "Yearly, by fare, vehicle and kind of day",
        OGL_TORONTO,
        "Trips, not people: a ride with a transfer is one trip. For 2015 it leaves out free rides at the Pan American Games.",
    ),
    # Held: not on the site until the publisher agrees (CONSENT_NEEDED above).
    "transit_reports.ttc_operating_statistics": _source(
        "toronto",
        "Toronto Transit Commission, operating statistics",
        "https://www.ttc.ca/transparency-and-accountability/Operating-Statistics",
        "Yearly, for the whole system",
        TTC_TERMS,
        "Trips, vehicles, routes and kilometres as the TTC printed them for that year. Later pages can revise an earlier year.",
    ),
    "transport.community_building_fund": _source(
        "federal",
        "Housing, Infrastructure and Communities Canada, Canada Community-Building Fund",
        "https://open.canada.ca/data/en/dataset/b61755fd-824b-469d-b75c-3448e31deb89",
        "Yearly, per municipality",
        OGL_CANADA,
        "It was called the Gas Tax Fund until 2021. Cities choose what to spend it on: transit, but also roads, water, waste and more. The list does "
        "not say what they chose. 2019-20 and 2021-22 hold one-time additions, each about as large as a year.",
        basis="fund_allocations",
    ),
    "transport.public_transit_fund": _source(
        "federal",
        "Housing, Infrastructure and Communities Canada, Canada Public Transit Fund",
        "https://housing-infrastructure.canada.ca/cptf-ftcc/bf-fb/allocations-eng.html",
        "Ten years in one sum, per transit service",
        CANADA_CA_TERMS,
        "Only the fund's steady part. Money for single projects and for agreements with large cities is decided apart. Quebec's cities are one line.",
        basis="fund_allocations",
    ),
    "transport.highway_programs": _source(
        "ontario",
        "Ontario, highway programs",
        "https://data.ontario.ca/dataset/https-www-ontario-ca-page-ontarios-highway-programs",
        "Per contract, planned or under way",
        ONTARIO_COPYRIGHT,
        "Costs are published as ranges, the widest “Over $1 billion”. Some of the same work is also in Ontario Builds.",
        basis="highway_ranges",
    ),
    "reports.auditor_reports": _source(
        "toronto",
        "Auditor General of Toronto, published reports",
        "https://www.torontoauditor.ca/reports/",
        "Per report: title, date and address",
        TORONTO_COPYRIGHT,
        "Titles and dates only. What the reports found is not read here: open them at the source.",
    ),
    "health.institutions": _source(
        "ontario",
        "Statistics Canada, table 10-10-0018 (health and social service institutions)",
        STATCAN + "1010001801",
        "Yearly, all of Ontario's institutions together",
        STATCAN_LICENCE,
        "The newest years are preliminary. Never add it to the ministries' spending, which pays for most of it.",
        basis="health_institutions",
    ),
    "health.residential_care": _source(
        None,
        "Statistics Canada, tables 13-10-0101 and 13-10-0102 (nursing and residential care homes)",
        STATCAN + "1310010101",
        "Yearly, publicly and privately run homes apart",
        STATCAN_LICENCE,
        "Takes in homes for people with disabilities, mental illness or addictions. The table of publicly run homes is published a year "
        "later than the other.",
        basis="care_homes",
    ),
    "health.population_by_age": _source(
        None,
        "Statistics Canada, table 17-10-0005 (population by age)",
        STATCAN + "1710000501",
        "Yearly, on July 1",
        STATCAN_LICENCE,
        "The newest years are revised as more is known.",
    ),
    "health.ambulance_response": _source(
        "ontario",
        "Ontario, land ambulance response times",
        "https://data.ontario.ca/dataset/land-ambulance-response-time-standard-response-times",
        "Yearly, per ambulance service and urgency of the call",
        OGL_ONTARIO,
        "Each service sets its own targets, so services cannot be compared. Results for 2023 are not filled in yet.",
    ),
    "health.toronto_ambulances": _source(
        "toronto",
        "City of Toronto, paramedic services",
        OPEN_TORONTO + "land-ambulance-response-time-standard/",
        "Yearly, for the whole city",
        OGL_TORONTO,
        "The City sets its own targets. The share of calls reached in time for 2025 is not handed in yet.",
    ),
    "wait_times.emergency": _source(
        "ontario",
        "Ontario Health, time spent in emergency departments",
        "https://www.ontariohealth.ca/system/reporting/performance/time-spent-in-emergency-departments.html",
        "Monthly for Ontario, the newest month for each hospital",
        ONTARIO_HEALTH_TERMS,
        "The average wait from arrival to the first assessment by a doctor, nurse practitioner or dentist, for the hospitals that the "
        "publisher lists.",
    ),
    "health.major_transfers": _source(
        "federal",
        "Department of Finance Canada, major federal transfers",
        "https://www.canada.ca/en/department-finance/programs/federal-transfers/major-federal-transfers.html",
        "Yearly, per province and transfer",
        CANADA_CA_TERMS,
        "The years still to come are preliminary. One-time additions to the Canada Health Transfer from 2019-20 to 2022-23 are left "
        "out, so those years are below what was paid.",
        basis="major_transfers",
    ),
    "public_accounts.transfers_by_province": _source(
        "federal",
        "Public Accounts of Canada, major transfer payments by province",
        OPEN_CANADA + "fcf3e4d7-054c-4165-ac34-b8809b2ae0cd",
        "Yearly, per province and transfer",
        OGL_CANADA,
        "Published in whole millions of dollars. Before 2009-10 the transfers for health and for social programs are one amount. Only "
        "cash is counted, not the tax room Ottawa gave up in 1977.",
        basis="payments",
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
    "government_finances.reference_tables": _source(
        "federal",
        "Department of Finance Canada, Fiscal Reference Tables",
        "https://www.canada.ca/en/department-finance/services/publications/fiscal-reference-tables/2026.html",
        "Yearly, federal since 1966-67 and provinces since 1990-91",
        CANADA_CA_TERMS,
        "The way of counting changed for federal years from 1983-84 on, and for Ontario in 1993-94 and 2005-06, so years on either side do not compare. Ontario's figures come from its own audited accounts.",
        basis="audited_accounts",
    ),
    "government_finances.accounts": _source(
        None,
        "Statistics Canada, table 10-10-0172 (government operations and balance sheet, yearly)",
        STATCAN + "1010017201",
        "Yearly, per level of government",
        STATCAN_LICENCE,
        "Calendar years. The figure for all governments together counts transfers between them once and includes the Canada and Quebec Pension Plans, so the levels do not add up to it.",
        basis="statistics_accounts",
    ),
    "government_finances.consolidated": _source(
        None,
        "Statistics Canada, table 10-10-0147 (consolidated governments)",
        STATCAN + "1010014701",
        "Yearly",
        STATCAN_LICENCE,
        "Fiscal years ending nearest to December 31. Leaves out the Canada and Quebec Pension Plans and government businesses.",
        basis="statistics_accounts",
    ),
    "government_finances.pension_plan": _source(
        None,
        "Statistics Canada, table 10-10-0022 (Canada Pension Plan)",
        STATCAN + "1010002201",
        "Yearly",
        STATCAN_LICENCE,
        None,
        basis="pension_plan",
    ),
    "government_finances.education": _source(
        "ontario",
        "Statistics Canada, table 10-10-0019 (universities, colleges and school boards)",
        STATCAN + "1010001901",
        "Yearly",
        STATCAN_LICENCE,
        "All of them in Ontario together. Most of the income of school boards, and part of that of universities and colleges, is provincial spending.",
        basis="statistics_accounts",
    ),
    "government_finances.enterprises": _source(
        None,
        "Statistics Canada, table 10-10-0023 (government business enterprises)",
        STATCAN + "1010002301",
        "Yearly",
        STATCAN_LICENCE,
        "All federal businesses together, and all of Ontario's.",
        basis="enterprise_results",
    ),
    "government_finances.liquor": _source(
        "ontario",
        "Statistics Canada, table 10-10-0012 (liquor authorities)",
        STATCAN + "1010001201",
        "Yearly",
        STATCAN_LICENCE,
        "The published taxes go to both governments.",
        basis="enterprise_results",
    ),
    "government_finances.cannabis": _source(
        "ontario",
        "Statistics Canada, table 10-10-0165 (cannabis authorities)",
        STATCAN + "1010016501",
        "Yearly",
        STATCAN_LICENCE,
        "The published taxes go to both governments.",
        basis="enterprise_results",
    ),
    "government_finances.school_boards": _source(
        "ontario",
        "Statistics Canada, table 37-10-0064 (school board expenditures)",
        STATCAN + "3710006401",
        "Yearly, per purpose and type of cost",
        STATCAN_LICENCE,
        "Calendar years until 2011, then fiscal years. From 2004 Ontario's figures are higher because its boards report in another way.",
        basis="school_boards",
    ),
    "government_finances.universities": _source(
        "ontario",
        "Statistics Canada, table 37-10-0026 (revenue of universities)",
        STATCAN + "3710002601",
        "Yearly, per source of revenue",
        STATCAN_LICENCE,
        "All universities in Ontario together, for every kind of fund.",
        basis="universities",
    ),
    "government_finances.public_employment": _source(
        None,
        "Statistics Canada, table 14-10-0202 (employment by industry, yearly)",
        STATCAN + "1410020201",
        "Yearly, per level of government",
        STATCAN_LICENCE,
        "People at work in government offices, police and courts. Schools, hospitals and transit are other industries and are not in it.",
    ),
    "government_finances.federal_debt": _source(
        "federal",
        "Statistics Canada, table 10-10-0002 (central government debt)",
        STATCAN + "1010000201",
        "Monthly",
        STATCAN_LICENCE,
        "Unaudited.",
        basis="federal_debt",
    ),
    "federal_finances.tax_expenditures": _source(
        "federal",
        "Department of Finance Canada, Report on Federal Tax Expenditures",
        "https://www.canada.ca/en/department-finance/services/publications/federal-tax-expenditures.html",
        "Yearly, per tax measure",
        OGL_CANADA,
        "The three newest years of each report are projections. Measures whose cost is not known or is kept confidential have no figure. The finance ministry warns against adding measures up.",
        basis="tax_expenditures",
    ),
    "federal_finances.crown_corporations": _source(
        "federal",
        "Public Accounts of Canada, Crown corporations",
        OPEN_CANADA + "d594608a-2882-40b9-ae8f-79d1a07ea029",
        "Yearly, per corporation",
        OGL_CANADA,
        "Corporations that depend on Parliament are also inside the government's own accounts.",
        basis="enterprise_results",
    ),
    "federal_finances.employment_insurance": _source(
        "federal",
        "Public Accounts of Canada, Employment Insurance Operating Account",
        OPEN_CANADA + "a0b27ff0-0f23-489e-840a-90464ba92e3a",
        "Yearly",
        OGL_CANADA,
        "The account was closed and started again in 2009-10.",
        basis="employment_insurance",
    ),
    "federal_finances.taxes_receivable": _source(
        "federal",
        "Public Accounts of Canada, aging of taxes receivable",
        OPEN_CANADA + "fd9ede21-859d-41d8-8c4a-d3f24d98ef55",
        "Yearly",
        OGL_CANADA,
        "The allowance is what the government does not expect to collect.",
        basis="taxes_receivable",
    ),
    "federal_finances.debt_charges": _source(
        "federal",
        "Public Accounts of Canada, public debt charges",
        OPEN_CANADA + "38be36d2-7c40-40c8-a782-783f4c56c4ce",
        "Yearly, per kind of debt",
        OGL_CANADA,
        None,
        basis="audited_accounts",
    ),
    "federal_finances.debts_written_off": _source(
        "federal",
        "Public Accounts of Canada, debts, obligations and claims written off or forgiven",
        OPEN_CANADA + "257d9576-1d54-43bd-aee8-294c955c956d",
        "Yearly, per organization and law",
        OGL_CANADA,
        "A write-off ends the effort to collect, not always the debt.",
        basis="money_given_up",
    ),
    "federal_finances.losses": _source(
        "federal",
        "Public Accounts of Canada, losses of public money or property",
        OPEN_CANADA + "024ec008-653b-4632-ade8-3d6c0c27729a",
        "Yearly, per organization and kind of loss",
        OGL_CANADA,
        "Losses of earlier years are listed again until they are settled; they are left out here. For tax cases before the courts, the amount is the revenue agency's estimate.",
        basis="losses",
    ),
    "federal_finances.settlements": _source(
        "federal",
        "Public Accounts of Canada, claims against the Crown, court awards and ex gratia payments",
        OPEN_CANADA + "d7ea1810-69d6-4934-a5ad-1cfdce27d45b",
        "Yearly, per organization",
        OGL_CANADA,
        "The people who were paid are not named here. A few amounts are withheld by the publisher.",
        basis="settlements",
    ),
    "federal_finances.land_and_buildings": _source(
        "federal",
        "Public Accounts of Canada, acquisition of land, buildings and works",
        OPEN_CANADA + "8776785b-445c-42bb-bb53-c29a1bff44dd",
        "Yearly, per contractor and project",
        OGL_CANADA,
        "Contracts under $250,000 are one line per department, and work done for other departments is one line. Years before 2009-10 are short of the total. "
        "{no_name_federal_finances_land_and_buildings}",
        basis="payments",
    ),
    "federal_finances.machinery_and_equipment": _source(
        "federal",
        "Public Accounts of Canada, acquisition of machinery and equipment",
        OPEN_CANADA + "2667652d-0484-4e93-b67e-9aa129cf152d",
        "Yearly, per kind of equipment",
        OGL_CANADA,
        "No supplier is named.",
        basis="federal_departments",
    ),
    "federal_finances.votes_before_2013": _source(
        "federal",
        "GC InfoBase, amounts voted by Parliament",
        OPEN_CANADA + "a35cf382-690c-4221-a971-cf0fd189a46f",
        "Yearly, per organization and vote",
        OGL_CANADA,
        "Only money that needs a vote. Spending set by law, more than half of the total, is not in it.",
        basis="parliament_votes",
    ),
    "federal_finances.main_estimates": _source(
        "federal",
        "Treasury Board Secretariat, Main Estimates by type of spending and by purpose",
        OPEN_CANADA + "e4f16feb-dc6f-438f-9d76-330f9e2251f5",
        "Yearly, per organization",
        OGL_CANADA,
        "Supplementary Estimates, asked for later in the year, come on top. The table by type for 2025-26 lacks VIA Rail and the Windsor-Detroit Bridge Authority.",
        basis="parliament_votes",
    ),
    "federal_finances.travel_hospitality": _source(
        "federal",
        "Government of Canada, Annual Expenditures on Travel, Hospitality and Conferences",
        OPEN_CANADA + "4ae27978-0931-49ab-9c17-0b119c0ba92f",
        "Yearly, per organization",
        OGL_CANADA,
        "Not every organization reports here, and the number that does has grown, so there is no government total and no trend.",
        basis="travel_totals",
    ),
    "federal_finances.position_reclassifications": _source(
        "federal",
        "Government of Canada, Position Reclassification",
        OPEN_CANADA + "f132b8a6-abad-43d6-b6ad-2301e778b1b6",
        "Per position",
        OGL_CANADA,
        "Few organizations reported before 2012. No cost is published.",
    ),
    "ontario_finances.annual_report": _source(
        "ontario",
        "Public Accounts of Ontario, Annual Report",
        "https://data.ontario.ca/dataset/public-accounts-annual-report",
        "Yearly, per sector and source of revenue",
        ONTARIO_TERMS,
        "Sectors were renamed and regrouped over the years. Each year is taken from the newest report that has it.",
        basis="ontario_consolidated",
    ),
    "ontario_finances.quarterly_revenue": _source(
        "ontario",
        "Ontario Quarterly Finances, revenue",
        "https://www.ontario.ca/page/ontario-quarterly-finances",
        "Yearly, updated each quarter",
        ONTARIO_TERMS,
        "A plan and a forecast for the year. What was received is in the audited accounts.",
        basis="ontario_outlook",
    ),
    "ontario_finances.standard_accounts": _source(
        "ontario",
        "Ontario Expenditure Estimates, standard accounts and Supplementary Estimates",
        "https://www.ontario.ca/page/expenditure-estimates",
        "Yearly, per ministry, type of spending and transfer program",
        ONTARIO_TERMS,
        "Only money the legislature votes. Amounts set by law, such as interest, are not in it. Supplementary Estimates come on top of the Estimates.",
        basis="ontario_estimates",
    ),
    "ontario_finances.school_board_finances": _source(
        "ontario",
        "Ontario Ministry of Education, school board financial reports",
        "https://data.ontario.ca/dataset/school-board-financial-reports-estimates-revised-estimates-and-financial-statements",
        "Yearly, per school board",
        OGL_ONTARIO,
        "School years, September to August, as the boards submitted them. Budgets are those at the start of the year, before later grants and pay settlements.",
        basis="school_boards",
    ),
    "ontario_finances.social_assistance": _source(
        "ontario",
        "Ontario, social assistance caseloads",
        "https://data.ontario.ca/dataset/social-assistance-caseloads",
        "Monthly",
        OGL_ONTARIO,
        "A case is a single person or a family.",
    ),
    "city_finances.property_tax": _source(
        "toronto",
        "Financial Information Return, Toronto: property tax by class",
        "https://efis.fma.csc.gov.on.ca/fir/",
        "Yearly, per class of property",
        OGL_ONTARIO,
        "What was billed, before write-offs. The school boards' part goes to the Province's school system, not to the City.",
        basis="property_tax",
    ),
    "city_finances.reserves": _source(
        "toronto",
        "Financial Information Return, Toronto: reserves",
        "https://efis.fma.csc.gov.on.ca/fir/",
        "Yearly, per purpose",
        OGL_ONTARIO,
        "Much of it may only be used for a set purpose, such as development charges.",
        basis="city_balances",
    ),
    "city_finances.debt": _source(
        "toronto",
        "Financial Information Return, Toronto: long-term debt",
        "https://efis.fma.csc.gov.on.ca/fir/",
        "Yearly, per purpose",
        OGL_ONTARIO,
        "Net of the money put aside to repay it.",
        basis="city_balances",
    ),
    "city_finances.companies": _source(
        "toronto",
        "Financial Information Return, Toronto: companies the City owns",
        "https://efis.fma.csc.gov.on.ca/fir/",
        "Yearly, per company",
        OGL_ONTARIO,
        "No company is listed for 2021 and 2022.",
        basis="enterprise_results",
    ),
    "city_finances.staff": _source(
        "toronto",
        "Financial Information Return, Toronto: staff",
        "https://efis.fma.csc.gov.on.ca/fir/",
        "Yearly, per service",
        OGL_ONTARIO,
        "Funded positions, full-time and part-time, not full-time equivalents.",
    ),
    "city_finances.attendance": _source(
        "toronto",
        "City of Toronto, council meeting attendance",
        OPEN_TORONTO + "members-of-toronto-city-council-meeting-attendance/",
        "Per member and session",
        OGL_TORONTO,
        "Absence has many ordinary reasons, such as illness or another meeting at the same time. Attendance before 2009 is not published.",
    ),
    "city_finances.police_by_command": _source(
        "toronto",
        "Toronto Police Service, personnel by command",
        OPEN_TORONTO + "police-annual-statistical-report-personnel-by-command/",
        "Yearly, per command",
        OGL_TORONTO,
        "Commands were reorganized over the years. The total is lower than in the table by rank, which also has volunteers and part-time staff.",
    ),
    "city_finances.police_by_rank": _source(
        "toronto",
        "Toronto Police Service, personnel by rank",
        OPEN_TORONTO + "police-annual-statistical-report-personnel-by-rank/",
        "Yearly, per rank",
        OGL_TORONTO,
        None,
    ),
} | {
    # One source for each table of what the package analysis/ read. The document's own address is in each row.
    f"analysis.{table}": _source(
        None,
        f"Reports read by a language model, {name}",
        "https://github.com/dcmshi/politics-tracker/tree/main/analysis",
        granularity,
        None,
        caveat,
        basis="model_read",
    )
    for table, name, granularity, caveat in (
        (
            "documents",
            "documents",
            "Per document",
            "Each document stays under its publisher's own terms. The summaries are the model's words, not the publisher's.",
        ),
        (
            "sections",
            "summaries of sections",
            "Per section",
            "The summaries are the model's words, not the publisher's.",
        ),
        (
            "findings",
            "auditors' findings",
            "Per finding or recommendation",
            "How serious a finding is follows the report's own words, by a scale in the instructions to the model.",
        ),
        ("figures", "amounts", "Per amount", "One amount can appear in several documents."),
        (
            "projects",
            "capital projects",
            "Per project and report",
            "A project is listed again in each later report.",
        ),
    )
}
