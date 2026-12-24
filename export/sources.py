"""What each loaded source is, in words for the reader: name, link, licence and limits.

Keys are the ``source`` values the loaders write. A source missing here still appears on
the About page, under its loader name, so a new loader never breaks the export.
"""

OPEN_CANADA = "https://open.canada.ca/data/en/dataset/"
OPEN_TORONTO = "https://open.toronto.ca/dataset/"
STATCAN = "https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid="

OGL_CANADA = "Open Government Licence – Canada"
OGL_ONTARIO = "Open Government Licence – Ontario"
OGL_TORONTO = "Open Government Licence – Toronto"
STATCAN_LICENCE = "Statistics Canada Open Licence"


def _source(name, url, granularity, licence, caveat):
    return {"name": name, "url": url, "granularity": granularity, "licence": licence, "caveat": caveat}


SOURCES = {
    "federal.fiscal_monitor": _source(
        "Statistics Canada, table 10-10-0133 (Fiscal Monitor data)", STATCAN + "1010013301", "Monthly", STATCAN_LICENCE,
        "Monthly figures are unaudited and differ from the audited year-end accounts, which add adjustments made after March."),
    "federal.contracts": _source(
        "Government of Canada, Proactive Publication of Contracts", OPEN_CANADA + "d8f85d91-7dec-4fd1-8055-483b77225d8b",
        "Per contract over $10,000", OGL_CANADA,
        "Values are what was agreed, not what was paid. How a contract was awarded is unknown for 40–50% of contracts "
        "in most years from 2010 to 2016."),
    "federal.grants": _source(
        "Government of Canada, Grants and Contributions", OPEN_CANADA + "432527ab-7aac-45b5-81d6-7597107a7013",
        "Per agreement", OGL_CANADA,
        "Values are commitments that can run for many years. Publication before about 2018 is incomplete."),
    "federal.infobase_org": _source(
        "GC InfoBase, authorities and expenditures", OPEN_CANADA + "a35cf382-690c-4221-a971-cf0fd189a46f", "Yearly, per department", OGL_CANADA,
        "Covers money voted by or reported to Parliament through departments. Benefits delivered through the tax system and "
        "Employment Insurance are outside it, so totals are lower than the monthly series."),
    "federal.infobase_object": _source(
        "GC InfoBase, expenditures by standard object", OPEN_CANADA + "a35cf382-690c-4221-a971-cf0fd189a46f", "Yearly, per expense type", OGL_CANADA,
        "The same dollars as the department figures, sorted by type of expense."),
    "federal.infobase_program": _source(
        "GC InfoBase, spending by program", OPEN_CANADA + "a35cf382-690c-4221-a971-cf0fd189a46f", "Yearly, per program", OGL_CANADA,
        "Compares spending with each department's own plan, set before the year began. Security agencies publish no program detail."),
    "parliament.bills": _source(
        "Parliament of Canada, LEGISinfo", "https://www.parl.ca/legisinfo/en/bills", "Per bill", None, None),
    "parliament.votes": _source(
        "House of Commons, recorded votes", "https://www.ourcommons.ca/members/en/votes", "Per vote", None,
        "Only recorded votes. Many decisions pass on a voice vote and leave no individual record."),
    "parliament.ballots": _source(
        "House of Commons, how each member voted", "https://www.ourcommons.ca/members/en/votes", "Per member and vote", None,
        "The House does not list who was absent."),
    "parliament.commons_expenses": _source(
        "House of Commons, Members' Expenditures", "https://www.ourcommons.ca/ProactiveDisclosure/en/members", "Quarterly, per member", None,
        "“Salaries” in this source pays each member's employees, not the member."),
    "parliament.politician_pay": _source(
        "Pay rates checked by hand", "https://www.ourcommons.ca/boie/en/by-laws-and-policies/mas/allowance-and-additional-salaries",
        "Per role", None, "Only rates confirmed on an official page are listed. Each row links to its page."),
    "ontario.fao_spending": _source(
        "Financial Accountability Office of Ontario, Expenditure Monitor", "https://fao-on.org/en/reports/?series=expenditure-monitor",
        "Quarterly, per ministry and program", None,
        "Unaudited. From 2024–25 the figures also include hospitals, school boards, colleges and agencies, so they are not "
        "comparable with earlier years."),
    "ontario.public_salaries": _source(
        "Ontario, Public Sector Salary Disclosure", "https://www.ontario.ca/page/public-sector-salary-disclosure", "Yearly, per person", OGL_ONTARIO,
        "Lists people paid $100,000 or more. That line has not moved since 1996, so inflation alone adds names each year."),
    "ontario.ontario_builds": _source(
        "Ontario Builds: key infrastructure projects", "https://data.ontario.ca/dataset/ontario-builds-key-infrastructure-projects",
        "Per project", OGL_ONTARIO, "Ontario's own share of each project's cost is not published."),
    "ontario.public_accounts_payments": _source(
        "Public Accounts of Ontario, Detailed Schedule of Payments",
        "https://data.ontario.ca/dataset/public-accounts-detailed-schedule-of-payments", "Yearly, per payee", "Ontario.ca Terms of Use", None),
    "ontario.public_accounts_ministries": _source(
        "Public Accounts of Ontario, Ministry Statements and Schedules",
        "https://data.ontario.ca/dataset/public-accounts-ministry-statements-and-schedules", "Yearly, per ministry and program",
        "Ontario.ca Terms of Use", None),
    "toronto.operating_budget": _source(
        "City of Toronto, approved operating budget", OPEN_TORONTO + "budget-operating-budget-program-summary-by-expenditure-category/",
        "Yearly, per division", OGL_TORONTO,
        "Approved budgets, not spending. Totals are gross and include charges between divisions. The 2022–2026 files no "
        "longer list about $1.0–1.2 billion a year of Toronto Water reserve contributions."),
    "toronto.capital_budget": _source(
        "City of Toronto, ten-year capital plan by ward", OPEN_TORONTO + "budget-capital-budget-plan-by-ward-10-yr-approved/",
        "Yearly, per project", OGL_TORONTO,
        "80–90% of the dollars are labelled “City Wide”. The 2014 file is incomplete and left out."),
    "toronto.police_budget": _source(
        "Toronto Police Service, budget by command", OPEN_TORONTO + "toronto-police-budget-by-command/", "Yearly, per command", OGL_TORONTO, None),
    "toronto.consulting": _source(
        "City of Toronto, consulting services expenditures", OPEN_TORONTO + "consulting-services-expenditures/", "Yearly, per contract", OGL_TORONTO,
        "Payments made in the year. The 2016 sheet prints a total of $11.1 million but its rows add to $31.9 million, which is used here."),
    "toronto.awarded_contracts": _source(
        "City of Toronto, awarded contracts", OPEN_TORONTO + "tobids-awarded-contracts/", "Per award", OGL_TORONTO,
        "Award amounts are ceilings set when the contract was signed, not payments."),
    "toronto.non_competitive_contracts": _source(
        "City of Toronto, non-competitive contracts", OPEN_TORONTO + "tobids-non-competitive-contracts/", "Per contract", OGL_TORONTO,
        "Published separately from competitive awards, with the City's stated reason."),
    "toronto.community_grants": _source(
        "City of Toronto, community grants", OPEN_TORONTO + "community-grants-allocations/", "Per grant and year", OGL_TORONTO,
        "In 2019 the amounts for two school food charities look swapped at the source."),
    "toronto.pcards": _source(
        "City of Toronto, purchasing-card transactions", OPEN_TORONTO + "pcard-expenditures/", "Per purchase", OGL_TORONTO,
        "Purchases by city staff. Cardholders are not named."),
    "toronto.council_votes": _source(
        "City of Toronto, council voting record", OPEN_TORONTO + "members-of-toronto-city-council-voting-record/", "Per member and vote", OGL_TORONTO,
        "About 75% of votes have no date, including nearly all council votes before November 2022."),
    "toronto.office_expenses": _source(
        "City of Toronto, councillor office expenses", OPEN_TORONTO + "councillors-constituency-services-office-expense-reporting/",
        "Yearly, per member and type", OGL_TORONTO,
        "Published as data for 2008 to March 2016 only. The 2013 file does not name councillors."),
    "toronto.council_travel": _source(
        "City of Toronto, council business travel", OPEN_TORONTO + "council-business-travel-expenses/", "Yearly, per member", OGL_TORONTO,
        "Covers 2016 to 2022."),
    "reference.cofog_component": _source(
        "Statistics Canada, table 10-10-0024 (spending by function)", STATCAN + "1010002401", "Yearly, per function", STATCAN_LICENCE,
        "Transport is inside “Economy and jobs” because Ontario's share is not published separately. Depreciation is left out."),
    "reference.provincial_finance": _source(
        "Statistics Canada, table 10-10-0017 (provincial finances)", STATCAN + "1010001701", "Yearly", STATCAN_LICENCE, None),
    "reference.cpi": _source(
        "Statistics Canada, table 18-10-0004 (consumer prices)", STATCAN + "1810000401", "Monthly", STATCAN_LICENCE,
        "The Toronto index covers the metropolitan area."),
    "reference.population": _source(
        "Statistics Canada, table 17-10-0009 (population)", STATCAN + "1710000901", "Quarterly", STATCAN_LICENCE, None),
    "reference.population_toronto": _source(
        "Statistics Canada, table 17-10-0155 (municipal population)", STATCAN + "1710015501", "Yearly", STATCAN_LICENCE,
        "Covers the City of Toronto only, not the metropolitan area."),
}


def source_ref(source, as_of=None, caveat=None):
    """The footer entry under a chart. ``caveat`` replaces the source's own."""
    info = SOURCES[source]
    return {"name": info["name"], "url": info["url"], "as_of": as_of.isoformat() if as_of else None,
            "caveat": caveat or info["caveat"]}
