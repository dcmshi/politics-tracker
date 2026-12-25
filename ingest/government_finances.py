"""Whole governments' finances: Finance Canada's Fiscal Reference Tables and Statistics Canada's
government accounts.

Both give revenue, spending, interest and debt for a government as a whole, year by year. They go
to core.finances, never to core.spending, because the departments' and ministries' own figures
there count part of the same money in other ways. Finance Canada follows each government's audited
accounts; Statistics Canada recounts them all by one set of rules, so that they can be compared.
"""

import re

import openpyxl

from ingest.common import raw_files, replace_source
from ingest.legislatures import _save_raw
from ingest.reference import DOLLARS, STATEMENT_COLUMN, statcan_table

FISCAL_YEAR = re.compile(r"\d{4}-\d\d")
FOOTNOTES = re.compile(r"\s*\(\d\)")
UNIT = re.compile(r"\s*\((millions of dollars|per cent[^)]*)\)", re.I)

FISCAL_PERIOD = """make_date(left(fiscal_year, 4)::INTEGER, 4, 1) AS period_start,
    make_date(left(fiscal_year, 4)::INTEGER + 1, 3, 31) AS period_end, 'year' AS grain"""

# --- Fiscal Reference Tables ------------------------------------------------------------

# Tables about the federal government that are in dollars and add something of their own.
FEDERAL_TABLES = (1, 3, 6, 7, 10, 11, 12, 13, 14, 15, 16)
ONTARIO_TABLE = 23
# Lines that are sums or differences of others but are not called "total".
DERIVED = re.compile(
    r"\btotal\b|surplus|deficit|\bnet (public )?debt\b|cost, net|requirement|excluding", re.IGNORECASE
)
# What is owed or held on 31 March. Every other line is an amount for the year.
BALANCES = re.compile(
    r"accumulated deficit$|\bdebt$|debt\(|liabilities|assets|derivatives|bonds|bills|pensions|holdings|amortized cost",
    re.IGNORECASE,
)
BALANCE_TABLES = (14, 15, 16)


def reference_table(sheet):
    """(title, unit, rows) of one sheet: a line per year and column, as printed.

    A heading is spread over several rows above the first year and is joined here. A unit
    ("millions of dollars", "per cent") stands above the first column it holds for.
    """
    grid = [list(row) for row in sheet.iter_rows(values_only=True)]
    years = [
        (place, column, match[0])
        for place, row in enumerate(grid)
        for column, cell in enumerate(row[:3])
        if isinstance(cell, str) and (match := FISCAL_YEAR.match(cell.strip()))
    ]
    if not years:
        return None, []
    first, year_column, _ = years[0]
    titles = [str(cell).strip() for row in grid[:first] for cell in row if cell and str(cell).strip()]
    title = UNIT.sub("", titles[1])
    # The title, and a unit in it, are above the headings and not part of them.
    unit = found[1].lower() if (found := UNIT.search(titles[1])) else None
    top = next(place for place, row in enumerate(grid) if titles[1] in [str(c).strip() for c in row if c]) + 1
    rows = []
    for column in range(year_column + 1, max(len(row) for row in grid)):
        values = [(year, grid[place][column]) for place, _, year in years]
        if not any(isinstance(value, int | float) for _, value in values):
            continue
        words = " ".join(str(row[column]).strip() for row in grid[top:first] if row[column] is not None)
        if found := UNIT.search(words):
            unit = found[1].lower()
        item = FOOTNOTES.sub("", UNIT.sub("", words))
        item = re.sub(r"(?<=\w)- (?=\w)|(?<=/) ", lambda gap: gap[0].strip(), " ".join(item.split()))
        sign = -1 if item.startswith("Less:") else 1  # printed as what to take away
        rows += [
            {"fiscal_year": year, "item": item, "unit": unit, "value": sign * float(value)}
            for year, value in values
            if isinstance(value, int | float)
        ]
    return title, rows


def load_reference_tables(con):
    """Federal finances since 1966-67 and every province's since 1990-91, from the audited accounts.

    All tables by fiscal year (1 to 32) are kept in raw.fiscal_reference_tables. core.finances has
    the federal ones in dollars and Ontario's. The accounting changed for the federal years from
    1983-84 on, and for Ontario in 1993-94 and 2005-06: a line across those years needs a break.
    """
    files = raw_files("page_links", "fiscal_reference_tables", "*.xlsx")
    if not files:
        print("note    government_finances.reference_tables: no spreadsheet, skipped")
        return
    book = openpyxl.load_workbook(files[-1], read_only=True, data_only=True)
    rows = []
    for name in book.sheetnames:
        number = re.match(r"\d+(?=\s|-)", name)
        if not number:
            continue
        table, lines = int(number[0]), []
        title, lines = reference_table(book[name])
        for line in lines:
            balance = table in BALANCE_TABLES or bool(BALANCES.search(line["item"]))
            # An adjustment to a balance is a flow, and so is interest, "public debt charges".
            balance = balance and not re.search(
                r"adjustments to accumulated|charges|requirement", line["item"], re.I
            )
            rows.append(
                {
                    "table_number": table,
                    "statement": title,
                    **line,
                    "kind": "balance" if balance else "flow",
                    "is_total": bool(DERIVED.search(line["item"]))
                    and "adjustments to" not in line["item"].lower(),
                    "source_file": files[-1].name,
                }
            )
    _save_raw(con, "fiscal_reference_tables", rows)
    replace_source(
        con,
        "core.finances",
        "government_finances.reference_tables",
        f"""
        SELECT CASE table_number WHEN {ONTARIO_TABLE} THEN 'ontario' ELSE 'federal' END AS level, fiscal_year,
            {FISCAL_PERIOD}, statement, item, kind, 'actual' AS measure, is_total, value * 1e6 AS amount,
            'audited_accounts' AS basis, source_file
        FROM raw.fiscal_reference_tables
        WHERE unit = 'millions of dollars' AND table_number IN {(*FEDERAL_TABLES, ONTARIO_TABLE)}
    """,
    )


# --- Statistics Canada ------------------------------------------------------------------

# Folder under data/raw/statcan/ -> (table number, column with the lines, column with the part of the
# public sector). The accounts of each government sector on one set of rules.
ACCOUNTS = {
    "all_governments_finance": ("10-10-0147", STATEMENT_COLUMN, '"Public sector components"'),
    "federal_finance": ("10-10-0016", STATEMENT_COLUMN, '"Public sector components"'),
    "college_university_finance": ("10-10-0019", STATEMENT_COLUMN, '"Public sector components"'),
    "pension_plan_finance": ("10-10-0022", STATEMENT_COLUMN, '"Public sector components"'),
    "government_business_finance": ("10-10-0023", STATEMENT_COLUMN, '"Public sector components"'),
    "government_finance_annual": (
        "10-10-0172",
        '"Statement of government operations and balance sheet"',
        '"Government sectors"',
    ),
}
# In table 10-10-0172 these lines and those below them are balances; it does not say so.
ANNUAL_BALANCES = """line IN ('Net worth', 'Non-financial assets', 'Financial assets', 'Liabilities', 'Net financial worth')
    OR line LIKE '%, financial assets' AND line NOT LIKE '%net acquisition of%'
    OR line LIKE '%, liabilities' AND line NOT LIKE '%net incurrence of%'"""

STATUS = "CASE SYMBOL WHEN 'p' THEN 'preliminary' WHEN 'r' THEN 'revised' END AS status"


def _load_accounts(con):
    """raw.statcan_government_accounts: Canada and Ontario from every table in ACCOUNTS.

    Revenue and expense lines are published twice, also as "Stocks". A line is a balance only if its
    two figures differ somewhere in the table (as in ingest.reference.load_finance_statement).
    """
    parts = []
    for place, (folder, (table, line, component)) in enumerate(ACCOUNTS.items()):
        with statcan_table(con, folder) as file:
            if file is None:
                continue
            columns = {row[0] for row in con.execute("DESCRIBE statcan").fetchall()}
            industry = next(
                (f'"{name}"' for name in columns if name.startswith("North American Industry")), "NULL"
            )
            shown = '"Display value"' if "Display value" in columns else "NULL"
            con.execute(f"""
                CREATE OR REPLACE TEMP TABLE accounts_{place} AS
                WITH lines AS (
                    SELECT CAST(REF_DATE AS INTEGER) AS ref_year, GEO AS geography, trim({component}) AS component,
                           {industry} AS industry, trim({line}) AS line, {shown} AS shown,
                           {DOLLARS} AS amount, {STATUS}
                    FROM statcan WHERE VALUE IS NOT NULL AND GEO IN ('Canada', 'Ontario')
                ), balances AS (
                    SELECT DISTINCT line FROM lines GROUP BY ref_year, geography, component, industry, line
                    HAVING count(DISTINCT amount) > 1
                )
                SELECT '{table}' AS table_id, * EXCLUDE (shown),
                    CASE WHEN shown = 'Stocks' OR shown IS NULL AND ({ANNUAL_BALANCES}) THEN 'balance' ELSE 'flow' END AS kind,
                    '{file}' AS source_file
                FROM lines WHERE shown IS DISTINCT FROM 'Stocks' OR line IN (SELECT line FROM balances)
            """)
            parts.append(f"SELECT * FROM accounts_{place}")
    if not parts:
        return False
    con.execute(f"CREATE OR REPLACE TABLE raw.statcan_government_accounts AS {' UNION ALL '.join(parts)}")
    for place in range(len(ACCOUNTS)):
        con.execute(f"DROP TABLE IF EXISTS accounts_{place}")
    return True


# The main lines have a code of one digit (revenue, expense) or two (their parts).
MAIN_LINES = (
    r"(regexp_matches(line, '\[\d\d?\]$') OR line IN ('Net operating balance', 'Net financial worth'))"
)
MAIN_TOTAL = r"NOT regexp_matches(line, '\[\d\d\]$')"
LINE_NAME = r"trim(regexp_replace(line, '\s*\[[\d, ]+\]$', ''))"
ANNUAL_TOTALS = """line IN ('Revenue', 'Taxes', 'Expense', 'Gross operating balance', 'Net operating balance', 'Net worth',
    'Net lending or borrowing', 'Net financial worth', 'Total expenditure', 'Financial assets', 'Liabilities',
    'Net acquisition of financial assets', 'Net incurrence of liabilities')"""


def load_accounts(con):
    """Government accounts by one set of rules: core.finances, level 'all' unless they are Ontario's.

    * every government together, and the federal, provincial and local ones apart, by calendar year
      since 1990 (10-10-0172). Transfers between them are left out of the consolidated figure, so
      the parts add up to more than the whole. "Provincial" is all provinces, not Ontario. The
      Canada and Quebec Pension Plans are in it
    * every government together, and Ontario with its local governments, by fiscal year since 2007
      and without the pension plans (10-10-0147): main lines
    * the Canada Pension Plan (10-10-0022), Ontario's universities, colleges and school boards
      (10-10-0019), and government businesses (10-10-0023): main lines, 2007 on
    """
    if not _load_accounts(con):
        return
    # The reference year is the fiscal year that ends closest to its 31 December: the one that ends in
    # March after it. Universities and local governments have other year ends.
    period = f"""{FISCAL_LABEL} AS fiscal_year,
        make_date(ref_year, 4, 1) AS period_start, make_date(ref_year + 1, 3, 31) AS period_end, 'year' AS grain"""
    replace_source(
        con,
        "core.finances",
        "government_finances.accounts",
        f"""
        SELECT 'all' AS level, ref_year::VARCHAR AS fiscal_year, make_date(ref_year, 1, 1) AS period_start,
            make_date(ref_year, 12, 31) AS period_end, 'year' AS grain, component AS organization,
            'Government accounts, calendar years' AS statement, line AS item,
            kind, 'actual' AS measure, {ANNUAL_TOTALS} AS is_total, amount, 'statistics_accounts' AS basis, source_file
        FROM raw.statcan_government_accounts WHERE table_id = '10-10-0172' AND geography = 'Canada'
    """,
    )
    for source, table, chosen, level, basis in (
        (
            "consolidated",
            "10-10-0147",
            "geography = 'Canada' AND component LIKE '%Canadian%' OR geography = 'Ontario'",
            "CASE geography WHEN 'Ontario' THEN 'ontario' ELSE 'all' END",
            "statistics_accounts",
        ),
        ("pension_plan", "10-10-0022", "component LIKE 'Canada pension plan%'", "'all'", "pension_plan"),
        ("education", "10-10-0019", "geography = 'Ontario'", "'ontario'", "statistics_accounts"),
        (
            "enterprises",
            "10-10-0023",
            """industry = 'All industries' AND (component LIKE '%, federal' AND geography = 'Canada'
               OR component LIKE '%, provincial and territorial' AND geography = 'Ontario')""",
            "CASE geography WHEN 'Ontario' THEN 'ontario' ELSE 'federal' END",
            "enterprise_results",
        ),
    ):
        replace_source(
            con,
            "core.finances",
            f"government_finances.{source}",
            f"""
            SELECT {level} AS level, {period}, component AS organization, 'Government accounts' AS statement,
                {LINE_NAME} AS item, kind, 'actual' AS measure, {MAIN_TOTAL} AS is_total, amount, '{basis}' AS basis, source_file
            FROM raw.statcan_government_accounts WHERE table_id = '{table}' AND ({chosen}) AND {MAIN_LINES}
        """,
        )


FISCAL_LABEL = "ref_year || '-' || lpad(((ref_year + 1) % 100)::VARCHAR, 2, '0')"


def _fiscal_label(column):
    """'2024/2025' -> '2024-25'."""
    return f"left({column}, 4) || '-' || right({column}, 2)"


def load_sales_agencies(con):
    """What Ontario makes from alcohol and cannabis: tables 10-10-0012 (2004-05 on) and 10-10-0165.

    The lines run from sales to net income, so most hold others. Net income goes to the province; the
    taxes are paid to both governments.
    """
    for source, folder, column in (
        ("liquor", "liquor_revenue", '"Liquor authorities"'),
        ("cannabis", "cannabis_revenue", '"Cannabis revenue"'),
    ):
        with statcan_table(con, folder) as file:
            if file is None:
                continue
            replace_source(
                con,
                "core.finances",
                f"government_finances.{source}",
                f"""
                WITH lines AS (SELECT {_fiscal_label("REF_DATE")} AS fiscal_year, trim({column}) AS item, {DOLLARS} AS amount
                               FROM statcan WHERE GEO = 'Ontario' AND VALUE IS NOT NULL)
                SELECT 'ontario' AS level, fiscal_year, {FISCAL_PERIOD}, 'Sales of {source}' AS statement, item, 'flow' AS kind,
                    'actual' AS measure, regexp_matches(item, '^(Net|Gross profit|Total)') AS is_total, amount,
                    'enterprise_results' AS basis, '{file}' AS source_file
                FROM lines
            """,
            )


FISCAL_FROM = 2012  # the first year of table 37-10-0064 that is a fiscal one


def load_school_spending(con):
    """Table 37-10-0064: what Ontario's school boards spend, by purpose and by type, 1973 on.

    By calendar year until 2011, then by the fiscal year that starts in April. item is the purpose
    and detail the type of cost; a row with a total in either holds the others.
    """
    with statcan_table(con, "school_board_spending") as file:
        if file is None:
            return
        replace_source(
            con,
            "core.finances",
            "government_finances.school_boards",
            f"""
            WITH lines AS (SELECT REF_DATE::INTEGER AS ref_year, trim("Functions") AS item,
                               trim("Economic classification") AS detail, {DOLLARS} AS amount
                           FROM statcan WHERE GEO = 'Ontario' AND VALUE IS NOT NULL)
            SELECT 'ontario' AS level, CASE WHEN ref_year < {FISCAL_FROM} THEN ref_year::VARCHAR ELSE {FISCAL_LABEL} END AS fiscal_year,
                CASE WHEN ref_year < {FISCAL_FROM} THEN make_date(ref_year, 1, 1) ELSE make_date(ref_year, 4, 1) END AS period_start,
                CASE WHEN ref_year < {FISCAL_FROM} THEN make_date(ref_year, 12, 31)
                    ELSE make_date(ref_year + 1, 3, 31) END AS period_end, 'year' AS grain,
                'All school boards' AS organization, 'School board expenditures' AS statement, item, detail,
                'flow' AS kind, 'actual' AS measure, item LIKE 'Total%' OR detail LIKE 'Total%' AS is_total, amount,
                'school_boards' AS basis, '{file}' AS source_file
            FROM lines
        """,
        )


# The lines of table 37-10-0026 that do not overlap; the rest are parts of these.
UNIVERSITY_REVENUE = (
    "Federal",
    "Provincial",
    "Municipal",
    "Other provinces",
    "Foreign",
    "Tuition and other fees",
    "Total donations",
    "Total grants",
    "Investment",
    "Other types of revenues",
)


def load_university_revenue(con):
    """Table 37-10-0026: where the money of Ontario's universities comes from, 2000-01 on."""
    with statcan_table(con, "university_revenue") as file:
        if file is None:
            return
        replace_source(
            con,
            "core.finances",
            "government_finances.universities",
            f"""
            WITH lines AS (SELECT {_fiscal_label("REF_DATE")} AS fiscal_year, trim("Types of revenues") AS item, {DOLLARS} AS amount
                           FROM statcan WHERE GEO = 'Ontario' AND VALUE IS NOT NULL
                             AND "Types of universities" = 'Total universities' AND "Types of funds" = 'Total funds')
            SELECT 'ontario' AS level, fiscal_year, {FISCAL_PERIOD}, 'All universities' AS organization,
                'University revenue' AS statement, regexp_replace(item, '^Total (donations|grants)$', 'Private \\1') AS item,
                'flow' AS kind, 'actual' AS measure, item = 'Total revenues' AS is_total, amount,
                'universities' AS basis, '{file}' AS source_file
            FROM lines WHERE item IN {("Total revenues", *UNIVERSITY_REVENUE)}
        """,
        )


def load_public_employment(con):
    """Table 14-10-0202: how many people work in public administration in Ontario and Canada, 2001 on.

    core.counts, in people. Public administration is government offices, courts and police: teachers,
    nurses and transit workers are in other industries.
    """
    with statcan_table(con, "employment_by_industry") as file:
        if file is None:
            return
        column = '"North American Industry Classification System (NAICS)"'
        replace_source(
            con,
            "core.counts",
            "government_finances.public_employment",
            f"""
            SELECT 'all' AS level, REF_DATE AS fiscal_year, make_date(REF_DATE::INTEGER, 1, 1) AS period_start,
                make_date(REF_DATE::INTEGER, 12, 31) AS period_end, 'year' AS grain, GEO AS organization,
                trim(regexp_replace({column}, '\\s*\\[91\\d?\\]$', '')) AS item, 'people' AS unit,
                {column} LIKE '%[91]' AS is_total, VALUE::DOUBLE AS value, '{file}' AS source_file
            FROM statcan WHERE GEO IN ('Canada', 'Ontario') AND "Type of employee" = 'All employees' AND VALUE IS NOT NULL
              AND regexp_matches({column}, '\\[91\\d?\\]$')
        """,
        )


def load_federal_debt(con):
    """Table 10-10-0002: federal debt at the end of each month, April 2009 on.

    From the Fiscal Monitor, unaudited. The lines are nested, so all but the lowest hold others.
    """
    with statcan_table(con, "central_government_debt") as file:
        if file is None:
            return
        replace_source(
            con,
            "core.finances",
            "government_finances.federal_debt",
            f"""
            WITH lines AS (SELECT CAST(REF_DATE || '-01' AS DATE) AS month, "Central government debt" AS item, {DOLLARS} AS amount,
                          split_part(COORDINATE, '.', 2)::INTEGER AS member
                      FROM statcan WHERE VALUE IS NOT NULL),
            -- "Derivatives" is a line of the liabilities, and again of the assets
            named AS (SELECT * EXCLUDE (member), CASE WHEN count(*) OVER same > 1 THEN
                          CASE member WHEN min(member) OVER same THEN 'Liabilities' ELSE 'Financial assets' END END AS detail
                      FROM lines WINDOW same AS (PARTITION BY month, item))
            SELECT 'federal' AS level, year(month - INTERVAL 3 MONTH) || '-' || lpad(((year(month - INTERVAL 3 MONTH) + 1) % 100)::VARCHAR, 2, '0')
                AS fiscal_year, month AS period_start, last_day(month) AS period_end, 'month' AS grain,
                'Federal debt' AS statement, trim(regexp_replace(item, '^([A-E]\\.|[ab]\\)) |, \\([A-E] - [A-E]\\)$', '', 'g')) AS item,
                detail, 'balance' AS kind, 'actual' AS measure,
                regexp_matches(item, '^([A-E]\\.|[ab]\\) )') OR item IN ('Interest-bearing debt', 'Unmatured debt', 'Market debt',
                    'Market debt payable in Canadian currency', 'Market debt payable in foreign currencies') AS is_total,
                amount, 'federal_debt' AS basis, '{file}' AS source_file
            FROM named
        """,
        )


def load_reconciliation(con):
    """Table 10-10-0175: how the federal accounts become the statistics, line by line, 2018-19 on.

    Here a reference year is the fiscal year that ends in March of it, unlike in every other table.
    Kept in raw: it explains why two federal totals differ and holds no spending of its own.
    """
    with statcan_table(con, "accounts_reconciliation") as file:
        if file is not None:
            con.execute(f"""
                CREATE OR REPLACE TABLE raw.statcan_accounts_reconciliation AS
                SELECT CAST(REF_DATE AS INTEGER) AS ref_year, CAST(split_part(COORDINATE, '.', 2) AS INTEGER) AS position,
                    trim("Main reconciliation items") AS item, {DOLLARS} AS amount, '{file}' AS source_file
                FROM statcan WHERE VALUE IS NOT NULL ORDER BY ALL
            """)


LOADERS = {
    "reference_tables": load_reference_tables,
    "accounts": load_accounts,
    "sales_agencies": load_sales_agencies,
    "school_spending": load_school_spending,
    "university_revenue": load_university_revenue,
    "public_employment": load_public_employment,
    "federal_debt": load_federal_debt,
    "reconciliation": load_reconciliation,
}
