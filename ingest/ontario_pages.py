"""Ontario spending plans that are published only as web pages: the Estimates and the quarterly finances.

The Estimates are what each ministry asks the legislature for at the start of a year. The
quarterly finances give the finance ministry's plan and its newest forecast for the year under way.
"""

import re

from ingest.common import first_match, raw_files, replace_source
from ingest.legislatures import _html, _save_raw, _table_rows, _text
from ingest.ontario import money

DASHES = str.maketrans(dict.fromkeys("\u2010\u2011\u2012\u2013\u2014", "-"))
FOOTNOTE = re.compile(r"\s*footnote \d+\[\d+\]")
# "2026-2027" and "2026-27" are both used for one fiscal year.
YEAR = re.compile(r"(20\d\d)\s*-\s*(?:20)?(\d\d)(?!\d)")

PERIOD = """make_date(left(fiscal_year, 4)::INTEGER, 4, 1) AS period_start,
    make_date(left(fiscal_year, 4)::INTEGER + 1, 3, 31) AS period_end"""


def _clean(text):
    return " ".join(FOOTNOTE.sub("", text.translate(DASHES)).split())


def _rows(table):
    return [[_clean(cell) for cell in row] for row in _table_rows(table) if any(row)]


def _year(text):
    """The first fiscal year in a text, as '2026-27'."""
    return "-".join(YEAR.findall(text)[0])


# --- Expenditure Estimates ------------------------------------------------------------

SECTION = re.compile(r"(operating|capital) (expense|assets?)", re.I)
SUMMARY_NAME = "summary-table-10-"  # what every ministry asks for, on one page


def _sections(page):
    """(section, rows) of the program summary, which is one table or one for each section.

    The name of a section is a line of the table, its caption or, in 2016-17, the heading above it.
    """
    for table in page.xpath("//table"):
        rows = _rows(table)
        if not rows or [cell.lower() for cell in rows[0][:2]] != ["vote", "program"]:
            continue
        caption = table.xpath("./caption") or table.xpath("preceding::*[self::h3 or self::h4][1]")
        section, found = _clean(_text(caption[0])) if caption else "", []
        for row in rows[1:]:
            label = " ".join(row[:2]).strip()
            if SECTION.fullmatch(label) and not any(row[2:]):
                yield section, found
                section, found = label, []
            else:
                found.append(row)
        yield section, found


def estimates_rows(page):
    """Every program of one ministry's page: what it asks for, by operating and capital expense.

    Left out are adjustments that take in hospitals, school boards and agencies, as in the audited
    ministry statements, and assets (loans, buildings), which are not expenses.
    """
    result, seen = [], set()
    for section, rows in _sections(page):
        # A few captions are wrong. The wording of the section's first total is not.
        total = next((row[1] for row in rows if row[1].lower().startswith("total ")), "")
        kind = SECTION.search(total) or SECTION.match(section)
        # One page heads a table of single items like the summary, so a second one is not read.
        if not kind or kind[2].lower() != "expense" or kind[1].lower() in seen:
            continue
        if rows:
            seen.add(kind[1].lower())
        asked, lines, checked, has_total = 0.0, [], 0, False
        for vote, program, estimate, *_ in rows:
            amount = money(estimate) or 0.0
            if re.match(r"(ministry )?total\b", program, re.I):
                if "including" in program.lower():
                    break  # the total with adjustments
                has_total = True
                if abs(asked - amount) < 1:
                    checked = len(lines)
            # Special warrants are money released before the vote. The programs' amounts include it.
            elif not re.search(r"special warrants$", program, re.I):
                asked += amount
                lines.append(
                    {
                        "vote": vote or None,
                        "program": program,
                        "category": kind[1].capitalize(),
                        "amount": amount,
                    }
                )
        if has_total and not checked:
            raise ValueError(f"{section}: lines add up to {asked:,.0f} and to no total on the page")
        # What follows the last total that agrees is an adjustment.
        result += lines[:checked]
    return result


def load_estimates(con):
    """Expenditure Estimates, 2016-17 on: core.spending, measure budget.

    Each year's own Estimates, as tabled at the start of it. The restated figures for the two
    years before, which every page repeats, are left out: the audited accounts have those years.
    Supplementary Estimates, asked for during a year, are left out too. Volume 1 (ministries) is
    checked against its own summary table, which also gives the total of a ministry whose page
    could not be fetched. Volume 2 holds the offices of the legislature.
    """
    pages, summaries = [], {}
    for path in raw_files("reports", "ontario_estimates", "expenditure-estimates-volume-*.html"):
        if "summary-table-" in path.name and SUMMARY_NAME not in path.name:
            continue
        page = _html(path)
        title = _clean(_text(page.xpath("//h1")[0]))
        if SUMMARY_NAME in path.name:
            table = _rows(page.xpath("//table")[0])
            summaries[_year(table[0][1])] = path.name, {row[0]: money(row[1]) or 0.0 for row in table[1:]}
            continue
        if "Table of Contents" not in title:
            pages.append((_year(title), title, path, page))
    if not summaries:
        print("note    ontario_pages.estimates: no summary tables found, skipped")
        return
    rows = [
        {
            "fiscal_year": year,
            "volume": int(first_match(r"(?<=volume-)\d", path.name)),
            # Two ministries can share a page: "... for the Ministry of A/Expenditure Estimates for ...".
            "organization": re.sub(r"Expenditures? Estimates( for)?( the)? |\s*\(20[^)]*\)$", "", title),
            **row,
            "source_file": path.name,
        }
        for year, title, path, page in pages
        if year in summaries
        for row in estimates_rows(page)
    ]
    for year, (file_name, asked) in summaries.items():
        rows += _missing_ministries(year, file_name, asked, rows)
    _save_raw(con, "ontario_estimates", rows)
    replace_source(
        con,
        "core.spending",
        "ontario.estimates",
        f"""
        SELECT 'ontario' AS level, fiscal_year, {PERIOD}, 'year' AS grain, organization, program, category,
            'budget' AS measure, amount, source_file
        FROM raw.ontario_estimates WHERE amount <> 0
    """,
    )


def _missing_ministries(year, file_name, asked, rows):
    """The summary table's ministries that no page has, as one line each. Checks the year's total."""
    pages = {}
    for row in rows:
        if row["fiscal_year"] == year and row["volume"] == 1:
            pages[row["organization"]] = pages.get(row["organization"], 0) + row["amount"]
    amounts = [round(amount) for amount in pages.values()]
    total, missing = asked.pop("Total"), []
    for name, amount in asked.items():
        if round(amount) in amounts:
            amounts.remove(round(amount))
        elif amount:
            missing.append(
                {
                    "fiscal_year": year,
                    "volume": 1,
                    "organization": name,
                    "vote": None,
                    "program": None,
                    "category": None,
                    "amount": amount,
                    "source_file": file_name,
                }
            )
    found = sum(pages.values()) + sum(row["amount"] for row in missing)
    if abs(found - total) >= 1:
        raise ValueError(
            f"{year}: ministries add up to {found:,.0f}, not {total:,.0f}; "
            f"not matched: {', '.join(row['organization'] for row in missing)}"
        )
    return missing


# --- Quarterly finances ---------------------------------------------------------------

QUARTERS = {"first": 1, "second": 2, "third": 3}
# "Long-Term Care (Total)23": the number is a footnote.
NUMBERED = re.compile(r"(?<=[a-z)])\s?\d{1,2}$")
WHOLE = re.compile(r"\s*(\(total\)|(?<=\S )total)$", re.I)


def outlook_rows(page):
    """Each ministry's plan and forecast for the year, in millions of dollars.

    From 2017-18 a ministry has lines for its parts and one ending in "Total". The table is known
    by its last line, the total of all, which the ministries and interest have to add up to.
    """
    for table in page.xpath("//table"):
        rows = _rows(table)
        if len(rows) < 20 or len(rows[0]) < 4 or not re.match(r"total expense\b", rows[-1][0], re.I):
            continue
        lines = [[NUMBERED.sub("", row[0]), *row[1:]] for row in rows[1:-1]]
        wholes = [place for place, row in enumerate(lines) if WHOLE.search(row[0])]
        # Lines of their own: interest, savings and reserves below the last ministry, and, where the
        # parts are named "Ministry - part" and "Ministry (Base)", any line that is neither.
        named = any(" - " in row[0] for row in lines)
        kept = {*wholes, *range(max(wholes, default=-1) + 1, len(lines))} | {
            place
            for place, row in enumerate(lines)
            if named and " - " not in row[0] and not row[0].endswith("(Base)")
        }
        found = [
            {
                "organization": NUMBERED.sub("", WHOLE.sub("", row[0])).rstrip(","),
                "plan": money(row[1]) or 0.0,
                "outlook": money(row[2]) or 0.0,
            }
            for place, row in enumerate(lines)
            if place in kept
        ]
        for column, place in (("plan", 1), ("outlook", 2)):
            asked = sum(float(row[column]) for row in found)
            total = money(rows[-1][place]) or 0.0
            # The page rounds each line to a tenth of a million.
            if abs(asked - total) >= 5:
                raise ValueError(f"{column}: ministries add up to {asked:,.1f}, not {total:,.1f}")
        return found
    raise ValueError("no table of expense by ministry")


def load_quarterly_finances(con):
    """Quarterly finances, 2016-17 on: every edition in raw, the newest of each year in core.spending.

    measure budget is the plan of the year's budget (in 2018-19 of the fall statement that replaced
    it), and measure planned is the newest forecast for the whole year. Both are forecasts by the
    finance ministry for everything the province answers for, including hospitals, school boards
    and colleges, so they are not on the basis of the ministry statements. Nothing here is money spent.
    """
    rows = []
    for path in raw_files("reports", "ontario_quarterly_finances", "*-quarter-finances.html"):
        quarter = QUARTERS[first_match(r"(first|second|third)(?=-quarter)", path.name)]
        rows += [
            {"fiscal_year": _year(path.name), "quarter": quarter, **row, "source_file": path.name}
            for row in outlook_rows(_html(path))
        ]
    if not rows:
        print("note    ontario_pages.quarterly_finances: no pages found, skipped")
        return
    _save_raw(con, "ontario_quarterly_finances", rows)
    replace_source(
        con,
        "core.spending",
        "ontario.quarterly_finances",
        f"""
        WITH newest AS (
            SELECT * FROM raw.ontario_quarterly_finances
            QUALIFY quarter = max(quarter) OVER (PARTITION BY fiscal_year)
        )
        SELECT 'ontario' AS level, fiscal_year, {PERIOD}, 'year' AS grain, organization,
            CASE kind WHEN 'plan' THEN 'budget' ELSE 'planned' END AS measure, millions * 1e6 AS amount, source_file
        FROM (UNPIVOT newest ON plan, outlook INTO NAME kind VALUE millions)
    """,
    )


LOADERS = {"estimates": load_estimates, "quarterly_finances": load_quarterly_finances}
