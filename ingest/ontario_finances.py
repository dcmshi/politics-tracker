"""Ontario's finances beyond ministry spending: the audited accounts of the whole province, revenue
forecasts, the Estimates by type of spending, money asked for during a year, school boards, and
social assistance cases.

Everything goes to core.finances (core.counts for cases), never to core.spending: the ministries'
own accounts there hold the same money, counted another way.
"""

import csv
import re

import openpyxl

from ingest.common import first_match, raw_files, replace_source
from ingest.government_finances import FISCAL_PERIOD
from ingest.legislatures import _html, _save_raw, _text
from ingest.ontario import money
from ingest.ontario_pages import NUMBERED, QUARTERS, _clean, _rows, _year

PORTAL = "ontario_open_data"

# --- The Province's audited statements --------------------------------------------------

# Kind of file -> (statement, columns for the item and its detail).
ANNUAL_REPORT = {
    "revenue-by-source": ("Revenue by source", "Revenue type", "Revenue type details"),
    "revenue-by-sector": ("Revenue by sector", "Sector name", "Revenue detail"),
    "statement-of-operations": (
        "Statement of operations",
        "Revenue/Expense/Deficit",
        "Revenue/Expense/Deficit detail",
    ),
}


def load_annual_report(con):
    """The Province's consolidated statements, 2014-15 on: revenue by source and spending by sector.

    They take in hospitals, school boards and colleges, which the ministry statements do not. Each
    file has five or ten years and restates earlier ones: each year is taken from the newest file
    that has it. The names of sectors changed over the years and are kept as printed.
    """
    rows = []
    for path in raw_files(PORTAL, "public_accounts_annual_report", "*.csv"):
        kind = next((kind for kind in ANNUAL_REPORT if kind in path.name), None)
        if kind is None:
            continue
        statement, item, detail = ANNUAL_REPORT[kind]
        with path.open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                columns = {" ".join(name.split()): value for name, value in row.items() if name}
                rows.append(
                    {
                        "edition": first_match(r"20\d\d-\d\d", path.name),
                        "fiscal_year": columns["Year/Année"].strip(),
                        "statement": statement,
                        "item": " ".join(columns[item].split()),
                        "detail": " ".join(columns[detail].split()),
                        "millions": money(columns["Amount/Montant $ ($Millions)"]),
                        "source_file": path.name,
                    }
                )
    if not rows:
        print("note    ontario_finances.annual_report: no files, skipped")
        return
    _save_raw(con, "ontario_annual_report", rows)
    replace_source(
        con,
        "core.finances",
        "ontario_finances.annual_report",
        f"""
        WITH newest AS (
            SELECT * FROM raw.ontario_annual_report
            QUALIFY edition = max(edition) OVER (PARTITION BY statement, fiscal_year)
        )
        SELECT 'ontario' AS level, fiscal_year, {FISCAL_PERIOD}, statement, item, detail, 'flow' AS kind,
            'actual' AS measure, item LIKE 'Annual Surplus%' OR detail LIKE 'Total%' AS is_total, millions * 1e6 AS amount,
            'ontario_consolidated' AS basis, source_file
        FROM newest WHERE millions IS NOT NULL
    """,
    )


# --- Revenue in the quarterly finances ----------------------------------------------------

# Older pages name a group in fewer words, or put the total's name first.
REVENUE_GROUPS = (
    ("taxation", "Taxation"),
    ("government of canada", "Transfers from the Government of Canada"),
    ("other federal", "Transfers from the Government of Canada"),
    ("income from", "Income from government businesses"),
    ("government business", "Income from government businesses"),
    ("other non-tax", "Other revenue"),
)


def _millions(cell):
    return money(cell.replace("\u2015", "-")) or 0.0  # one page prints a horizontal bar for nothing


def revenue_rows(page):
    """Each source of revenue's plan and forecast for the year, in millions of dollars.

    The table is known by the line "Total Revenue", which the lines have to add up to.
    """
    for table in page.xpath("//table"):
        rows = _rows(table)
        last = next(
            (place for place, row in enumerate(rows) if re.match(r"total revenue\b", row[0], re.I)), 0
        )
        if last < 20 or len(rows[0]) != 4:
            continue
        rows = rows[: last + 1]  # one page has a note below the total
        found = []
        for label, plan, outlook, _ in rows[1:-1]:
            name = NUMBERED.sub("", label)
            group = next((group for start, group in REVENUE_GROUPS if start in name.lower()), None)
            if group is None:
                raise ValueError(f"no group for {label!r}")
            if re.search(r"\btotal\b", name, re.I):
                continue
            found.append(
                {
                    "revenue_group": group,
                    "item": name.split(" - ", 1)[-1],
                    "plan": _millions(plan),
                    "outlook": _millions(outlook),
                }
            )
        for column, place in (("plan", 1), ("outlook", 2)):
            asked, total = sum(float(row[column]) for row in found), _millions(rows[-1][place])
            if abs(asked - total) >= 5:
                raise ValueError(f"{column}: revenue adds up to {asked:,.0f}, not {total:,.0f}")
        return found
    raise ValueError("no table of revenue by source")


def load_quarterly_revenue(con):
    """Revenue in the quarterly finances, 2016-17 on: every edition in raw, each year's newest in core.

    The companion of ontario_pages.quarterly_finances, which reads the expense table of the same
    pages. These are forecasts; what came in is in load_annual_report. They are the only yearly
    figures that show each government business (lottery, liquor, electricity) on a line of its own.
    """
    rows = []
    for path in raw_files("reports", "ontario_quarterly_finances", "*-quarter-finances.html"):
        quarter = QUARTERS[first_match(r"(first|second|third)(?=-quarter)", path.name)]
        rows += [
            {"fiscal_year": _year(path.name), "quarter": quarter, **row, "source_file": path.name}
            for row in revenue_rows(_html(path))
        ]
    if not rows:
        return
    _save_raw(con, "ontario_quarterly_revenue", rows)
    replace_source(
        con,
        "core.finances",
        "ontario_finances.quarterly_revenue",
        f"""
        WITH newest AS (
            SELECT * FROM raw.ontario_quarterly_revenue QUALIFY quarter = max(quarter) OVER (PARTITION BY fiscal_year)
        )
        SELECT 'ontario' AS level, fiscal_year, {FISCAL_PERIOD}, 'Revenue outlook' AS statement, revenue_group AS item,
            item AS detail, 'flow' AS kind, CASE column_name WHEN 'plan' THEN 'budget' ELSE 'planned' END AS measure,
            false AS is_total, millions * 1e6 AS amount, 'ontario_outlook' AS basis, source_file
        FROM (UNPIVOT newest ON plan, outlook INTO NAME column_name VALUE millions)
    """,
    )


# --- Estimates: standard accounts ---------------------------------------------------------

VOTE_ITEM = re.compile(r"(\d{2,4})\s*-\s*(\d+)")
# Lines of these names are types of spending themselves; anything else with an amount belongs to the
# type named above it, as the programs under "Transfer payments" do.
ACCOUNTS = re.compile(
    r"(salaries and wages|employee benefits|transportation and communications?|services|supplies and equipment|"
    r"transfer payments|other transactions)$",
    re.I,
)
SECTION = re.compile(r"(operating|capital) (expense|assets?)\b", re.I)


def standard_accounts(table):
    """Lines of a "Standard account" table: vote, item, type of spending, detail, amount.

    Each item lists its types of spending, a total "to be voted", and often the same money again
    under "Sub-items", which is skipped. Yields (lines, total to be voted) for each item, so that
    the caller can check one against the other.
    """
    item, lines, account, skipping, section = None, [], None, False, None
    for row in _rows(table)[1:]:
        code, label = row[0], (row[1] if len(row) > 1 else "")
        amounts = [value for cell in row[2:] if re.search(r"\d", cell) and (value := money(cell)) is not None]
        vote = VOTE_ITEM.search(code)
        if vote:
            item, lines, account, skipping = (vote[1], vote[2], label), [], None, False
        heading = (code or label) if not amounts else ""
        if SECTION.fullmatch(heading.strip()):
            section = heading.strip().capitalize()
            continue
        if item is None or (vote and not amounts):
            continue
        text = label.strip()
        if re.match(r"total\b", text, re.I):
            if not skipping and "to be voted" in text.lower() and amounts:
                kind = SECTION.search(text)
                yield (
                    [{**line, "section": kind[0].capitalize() if kind else section} for line in lines],
                    amounts[-1],
                )
            skipping = True  # what follows is the same money by sub-item, or law-based amounts
            continue
        if re.match(r"sub-?\s?items?", text, re.I):
            skipping = True
        if re.match(r"sub-?\s?total", text, re.I) or skipping:
            continue
        if not amounts:
            account = text or account
            continue
        amount = amounts[0]
        if re.match(r"less\b", text, re.I):
            amount, account, text = -abs(amount), "Recoveries", re.sub(r"^less\s*:?\s*", "", text, flags=re.I)
        elif ACCOUNTS.match(text):
            account = text
        lines.append(
            {
                "vote": item[0],
                "item_number": item[1],
                "item": item[2],
                "account": (account or text).capitalize(),
                "detail": None if (account or text) == text else text,
                "amount": amount,
            }
        )


MINISTRY = re.compile(
    r"\s*[-,(]?\s*(supplementary )?(expenditures? )?estimates\b( for)?( the)?|\s*[-,(:]*\s*20\d\d.*$", re.I
)


def load_standard_accounts(con):
    """The Estimates by type of spending and transfer program, 2015-16 on, main and supplementary.

    core.spending (ontario.estimates) has the same main Estimates by program. This adds what the money
    is for: salaries, services, and each transfer payment by name, and what was asked for during the
    year (Supplementary Estimates). Only money to be voted is here; amounts set by law are not. An item
    whose lines do not add up to its printed total is kept in raw with checked = false, not in core.
    """
    rows = []
    for path in raw_files("reports", "ontario_estimates", "*.html"):
        if "summary-table-" in path.name:
            continue
        page = _html(path)
        headings = page.xpath("//h1")
        title = _clean(_text(headings[0])) if headings else ""
        if not re.search(r"20\d\d", title) or "Table of Contents" in title:
            continue
        for table in page.xpath("//table"):
            first = table.xpath(".//tr")
            if not first or "standard account" not in _text(first[0]).lower():
                continue
            for lines, total in standard_accounts(table):
                checked = abs(sum(line["amount"] for line in lines) - total) < 1
                rows += [
                    {
                        "fiscal_year": _year(title),
                        "is_supplementary": "supplementary" in title.lower(),
                        "organization": " ".join(MINISTRY.sub(" ", title).split()),
                        **line,
                        "checked": checked,
                        "source_file": path.name,
                    }
                    for line in lines
                ]
    if not rows:
        print("note    ontario_finances.standard_accounts: no pages, skipped")
        return
    _save_raw(con, "ontario_standard_accounts", rows)
    replace_source(
        con,
        "core.finances",
        "ontario_finances.standard_accounts",
        f"""
        SELECT 'ontario' AS level, fiscal_year, {FISCAL_PERIOD}, organization,
            CASE WHEN is_supplementary THEN 'Supplementary Estimates' ELSE 'Estimates' END AS statement,
            account AS item, detail, 'flow' AS kind, 'budget' AS measure, false AS is_total, sum(amount) AS amount,
            'ontario_estimates' AS basis, source_file
        FROM raw.ontario_standard_accounts WHERE checked AND section LIKE '%expense' GROUP BY ALL HAVING sum(amount) <> 0
    """,
    )


# --- School boards ------------------------------------------------------------------------

# The parts of each board's return that are kept; the files have about 24,000 lines for each board.
BOARD_SCHEDULES = {
    "Sch. 01: Consolidated Statement of Financial Position": "Financial position",
    "Sch. 01.1: Consolidated Statement of Operations": "Statement of operations",
    "Sec. 01A: Summary of Allocations": "Provincial funding",
    "Sch. 09: Revenues": "Revenue",
}
# The one line kept of the schedule of revenue, as the statement of operations does not show it: what the Province paid in
# the year for earlier years, inside "Provincial Grants - Other". Other lines there hold remarks in words, some with names.
EARLIER_GRANTS = "Grant Adjustments"
# "Total Instruction Expenses", "Instruction Expenses Total:" and "Other Expenses." -> one name each
BOARD_ITEM = r"""CASE WHEN category LIKE 'Total % Category' THEN category
    ELSE regexp_replace(category, '^Total | Total:?$|[:.]$', '', 'g') END"""


def school_board_rows(path):
    """The kept lines of one year's file, one row per board."""
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle)
        header = next(reader)
        boards = [
            (place, " ".join(name.split())) for place, name in enumerate(header) if place > 7 and name.strip()
        ]
        for row in reader:
            schedule = BOARD_SCHEDULES.get(row[1].strip())
            if schedule is None:
                continue
            cell, _, _, year, _, account, category, part = (" ".join(value.split()) for value in row[:8])
            if schedule == "Revenue" and category != EARLIER_GRANTS:
                continue
            for place, board in boards:
                amount = money(row[place]) if re.search(r"\d", row[place]) else None
                if amount is not None:
                    yield {
                        "fiscal_year": year,
                        "board": board,
                        "schedule": schedule,
                        "cell": cell,
                        "account": account,
                        "category": category,
                        "part": part,
                        "amount": amount,
                        "source_file": path.name,
                    }


def load_school_board_finances(con):
    """Every Ontario school board's budget and spending, 2019-20 on, as the boards report them.

    A school year runs from September to August. "Provincial Legislative Grants" and the education
    property tax are the Province's money: the ministry's grants to boards are in core.spending and
    core.payments as well, so these figures are never added to the Province's.
    """
    rows = [
        row for path in raw_files(PORTAL, "school_board_finances", "*.csv") for row in school_board_rows(path)
    ]
    if not rows:
        print("note    ontario_finances.school_board_finances: no files, skipped")
        return
    _save_raw(con, "ontario_school_board_finances", rows)
    replace_source(
        con,
        "core.finances",
        "ontario_finances.school_board_finances",
        f"""
        SELECT 'ontario' AS level, fiscal_year, make_date(left(fiscal_year, 4)::INTEGER, 9, 1) AS period_start,
            make_date(left(fiscal_year, 4)::INTEGER + 1, 8, 31) AS period_end, 'year' AS grain, board AS organization,
            schedule AS statement, {BOARD_ITEM} AS item, 'flow' AS kind,
            -- each line is printed for the year's budget, the year and the year before
            CASE WHEN part LIKE 'Budget%' THEN 'budget' ELSE 'actual' END AS measure,
            category LIKE 'Total % Category' OR category LIKE '%Surplus%' AS is_total, amount,
            'school_boards' AS basis, source_file
        FROM raw.ontario_school_board_finances
        WHERE schedule = 'Statement of operations' AND (part LIKE 'Budget%' OR part LIKE 'Current Year Actual%')
          AND category NOT LIKE '%Surplus%at %' AND category NOT LIKE '%PSAS%' AND category NOT LIKE 'Adjusted%'
        UNION ALL
        SELECT 'ontario', fiscal_year, make_date(left(fiscal_year, 4)::INTEGER, 9, 1), make_date(left(fiscal_year, 4)::INTEGER + 1, 8, 31),
            'year', board, schedule, 'Grants for earlier years', 'flow', 'actual', false, amount, 'school_boards', source_file
        FROM raw.ontario_school_board_finances WHERE schedule = 'Revenue' AND category = '{EARLIER_GRANTS}'
    """,
    )


# --- Social assistance --------------------------------------------------------------------


def load_social_assistance(con):
    """Cases and people on social assistance each month since 1969: core.counts.

    A case is a single person or a family. Until 1997 the figures cover the programs that came before
    Ontario Works and the Ontario Disability Support Program.
    """
    rows = []
    for path in raw_files(PORTAL, "social_assistance_caseloads", "*.xlsx"):
        sheet = openpyxl.load_workbook(path, read_only=True, data_only=True)["Monthly"]
        lines = sheet.iter_rows(values_only=True)
        header = [str(cell or "").strip() for cell in next(lines)]
        for line in lines:
            record = dict(zip(header, line, strict=False))
            if record.get("Year") is None:
                continue
            rows.append(
                {
                    "year": record["Year"],
                    "month": record["Month"],
                    "cases": record["Cases"],
                    # not published for the earliest years: "na"
                    "beneficiaries": people if isinstance(people := record["Beneficiaries"], int) else None,
                    "source_file": path.name,
                }
            )
    if not rows:
        print("note    ontario_finances.social_assistance: no file, skipped")
        return
    _save_raw(con, "ontario_social_assistance", rows)
    replace_source(
        con,
        "core.counts",
        "ontario_finances.social_assistance",
        """
        SELECT 'ontario' AS level, year(month_start - INTERVAL 3 MONTH) || '-'
                || lpad(((year(month_start - INTERVAL 3 MONTH) + 1) % 100)::VARCHAR, 2, '0') AS fiscal_year,
            month_start AS period_start, last_day(month_start) AS period_end, 'month' AS grain, 'Social assistance' AS item,
            unit, false AS is_total, value, source_file
        FROM (UNPIVOT (SELECT make_date(year, month, 1) AS month_start, cases, beneficiaries AS people, source_file
                       FROM raw.ontario_social_assistance) ON cases, people INTO NAME unit VALUE value)
    """,
    )


LOADERS = {
    "annual_report": load_annual_report,
    "quarterly_revenue": load_quarterly_revenue,
    "standard_accounts": load_standard_accounts,
    "school_board_finances": load_school_board_finances,
    "social_assistance": load_social_assistance,
}
