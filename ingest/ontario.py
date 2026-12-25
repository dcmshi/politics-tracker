"""Government of Ontario loaders: salaries, payments, spending, projects."""

import csv
import io
import re
import tempfile
import zipfile
from pathlib import Path

import openpyxl

from ingest.common import RAW_DIR, first_match, raw_files, replace_source, sql_path
from ingest.names import name_kind, stated_name, without_markup

# --- Helpers ------------------------------------------------------------------


def read_csv_rows(path):
    """All rows of a CSV as lists of strings.

    Older Ontario files are Windows-1252 and newer ones UTF-8 with a byte-order
    mark; nothing in the file says which, so UTF-8 is tried first (it fails
    cleanly on Windows-1252 accents).
    """
    data = Path(path).read_bytes()
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1252", errors="replace")
    return list(csv.reader(io.StringIO(text, newline="")))


def create_table(con, table, columns, rows):
    """CREATE OR REPLACE a table from an iterable of rows.

    ``columns`` maps column name -> SQL type. Rows go through a temporary CSV
    because DuckDB bulk-loads that far faster than row inserts. Empty strings
    become NULL.
    """
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "rows.csv"
        with path.open("w", encoding="utf-8", newline="") as handle:
            csv.writer(handle).writerows(rows)
        types = ", ".join(f"'{name}': '{sql_type}'" for name, sql_type in columns.items())
        kind = "TEMP TABLE" if table.startswith("temp.") else "TABLE"
        con.execute(
            f"CREATE OR REPLACE {kind} {table} AS SELECT * FROM read_csv({sql_path(path)}, "
            f"columns={{{types}}}, header=false, delim=',', quote='\"', escape='\"', "
            "auto_detect=false, max_line_size=10000000)"
        )


def money(text):
    """'$1,234.50', '(1,234)' or '1234.5' as a float; blank, a dash or N/A as None."""
    if text is None or isinstance(text, (int, float)):
        return text
    try:
        return float(text)  # as most are written; the rest of this is slow for millions of salaries
    except ValueError:
        pass
    # "$128,059,85" is a published typo for "$128,059.85".
    cleaned = re.sub(r",(\d\d)$", r".\1", text.strip())
    cleaned = re.sub(r"[$,\s\u00a0]", "", cleaned)
    negative = cleaned.startswith("(") and cleaned.endswith(")")
    cleaned = cleaned.strip("()")
    if cleaned in ("", "-", "\u2013", "\u2014", "N/A"):
        return None
    return -float(cleaned) if negative else float(cleaned)


def clean(text):
    """Trim and collapse whitespace (headers and names contain line breaks)."""
    return " ".join(str(text).split()) if text is not None else ""


# --- Sunshine List ------------------------------------------------------------

SALARY_COLUMNS = {
    "year": "INTEGER",
    "sector_published": "VARCHAR",
    "employer": "VARCHAR",
    "last_name": "VARCHAR",
    "first_name": "VARCHAR",
    "job_title": "VARCHAR",
    "salary": "DOUBLE",
    "benefits": "DOUBLE",
    "source_file": "VARCHAR",
}


def salary_field(header):
    """Which field a published column holds; names changed over the years."""
    name = re.sub(r"[^a-z]", "", header.lower())
    for field, words in {
        "status": ("status",),
        "sector": ("sector",),
        "last_name": ("surname", "lastname"),
        "first_name": ("givenname", "firstname"),
        "salary": ("salary",),
        "benefits": ("benefits",),
        "employer": ("employer", "organization"),
        "job_title": ("position", "jobtitle", "title"),
        "year": ("year",),
    }.items():
        if any(word in name for word in words):
            return field
    return None


def salary_files():
    """{year: (list files, addendum files)}, one source and release per year.

    Left out: "no salaries" files (organizations with nothing to disclose).

    A re-issued file differs from the old one only in the release date at the
    end of its name, or in "-with-addendum" (2015); both can be on disk, and
    only the latest is used.
    """
    found = {}
    for spider, name in (("ontario_open_data", "sunshine_list"), ("ontario_sunshine", "")):
        for path in raw_files(spider, name, "**/*.csv"):
            relative = path.relative_to(RAW_DIR / spider).as_posix().lower()
            years = re.findall(r"(?<!\d)(?:19|20)\d\d(?!\d)", relative)
            if not years or re.search(r"no-?salar|dictionary", relative):
                continue
            is_addendum = bool(re.search(r"(?<!with-)addend", relative))
            release = re.search(r"\d{4}-\d\d-\d\d$", path.stem)
            dated = (release[0] if release else "", "with-addendum" in relative, path)
            series = re.sub(r"-with-addendum|[-_]?\d{4}-\d\d-\d\d$", "", path.stem.lower())
            kinds = found.setdefault((int(years[0]), spider), ({}, {}))
            releases = kinds[is_addendum]
            releases[series] = max(releases.get(series, dated), dated)
    # Where both portals have a year, ontario.ca is the maintained copy. A year
    # with only an addendum on disk is incomplete and left out.
    return {
        year: tuple([path for *_, path in releases.values()] for releases in kinds)
        for (year, _), kinds in sorted(found.items())
        if kinds[0]
    }


def salary_records(path):
    header, *rows = read_csv_rows(path)
    fields = [salary_field(cell) for cell in header]
    for row in rows:
        if any(cell.strip() for cell in row):
            record = dict(zip(fields, map(clean, row), strict=False))
            record["salary"] = money(record["salary"])
            record["benefits"] = money(record.get("benefits"))
            record["source_file"] = path.name
            yield record


def apply_addendum(records, corrections):
    """Apply a year's published corrections, unless the list already has them.

    Most main lists were re-issued with their addendum already applied, and
    applying it again would duplicate people. 2012 and 2013 were not. The two
    cases are told apart by whether the addendum's additions are in the list.
    In a re-issued list some "deleted" people still appear once (2006, 2017):
    the deletion removed a second copy of them, so that row is kept.
    """

    def person(record):
        return record["last_name"].lower(), record["first_name"].lower()

    def employer(record):
        # Addenda add a French name after a slash.
        return record["employer"].split(" / ")[0].lower()

    listed = {(person(r), r["salary"]) for r in records}
    # 1997's addendum has no status column; it only holds additions.
    additions = [c for c in corrections if c.get("status", "added").lower().startswith("add")]
    if sum((person(c), c["salary"]) in listed for c in additions) * 2 >= len(additions):
        return records

    by_person: dict[tuple[str, str], list[dict]] = {}
    for record in records:
        by_person.setdefault(person(record), []).append(record)
    replaced = set()
    for correction in corrections:
        if correction in additions:
            continue
        namesakes = [r for r in by_person.get(person(correction), []) if id(r) not in replaced]
        matches = [r for r in namesakes if employer(r) == employer(correction)] or [
            r for r in namesakes if r["salary"] == correction["salary"]
        ]
        if matches:
            # Someone seconded appears twice under one employer: prefer the
            # row in the same sector.
            replaced.add(id(min(matches, key=lambda r: r["sector"] != correction["sector"])))
    kept = [r for r in records if id(r) not in replaced]
    return kept + [c for c in corrections if not c["status"].lower().startswith("delet")]


def salary_rows(files):
    for year, (lists, addenda) in files.items():
        records = [record for path in lists for record in salary_records(path)]
        for path in addenda:
            records = apply_addendum(records, list(salary_records(path)))
        for record in records:
            yield [
                year,
                record.get("sector"),
                record["employer"],
                record["last_name"],
                record["first_name"],
                record.get("job_title"),
                record["salary"],
                record["benefits"],
                record["source_file"],
            ]


# One label per sector across years; wording, punctuation and case drifted.
# - Until 2002 ministries, judiciary and legislature were one "Ontario Public
#   Service" sector; it is counted with the ministries.
# - Hydro One was listed together with Ontario Power Generation and later left
#   the disclosure, so the two labels stay separate rather than imply a drop.
# - People seconded to a ministry are listed under "Seconded (<ministry>)*"
#   while their home employer pays them.
SALARY_SECTOR_SQL = """
    CASE
        WHEN sector_published ILIKE 'Seconded%' THEN 'Seconded to Ministries'
        WHEN sector_published ILIKE '%Judiciary%' THEN 'Government of Ontario - Judiciary'
        WHEN sector_published ILIKE '%Legislative%'
            THEN 'Government of Ontario - Legislative Assembly and Offices'
        WHEN sector_published ILIKE 'Government of Ontario%' OR sector_published ILIKE 'Ontario Public Service%'
            THEN 'Government of Ontario - Ministries'
        WHEN sector_published ILIKE '%Hydro One%' THEN 'Hydro One and Ontario Power Generation'
        WHEN sector_published ILIKE 'Ontario Power Generation%' THEN 'Ontario Power Generation'
        WHEN sector_published ILIKE 'Hospitals%' THEN 'Hospitals & Boards of Public Health'
        WHEN sector_published ILIKE 'Municipalities%' THEN 'Municipalities & Services'
        WHEN sector_published ILIKE 'Crown Agencies%' THEN 'Crown Agencies'
        WHEN sector_published ILIKE 'School Boards%' THEN 'School Boards'
        WHEN sector_published ILIKE 'Universities%' THEN 'Universities'
        WHEN sector_published ILIKE 'Colleges%' THEN 'Colleges'
        WHEN sector_published ILIKE 'Other Public Sector%' THEN 'Other Public Sector Employers'
        ELSE sector_published
    END
"""


def load_public_salaries(con):
    """Public sector salary disclosure ("Sunshine List"), 1996 onward.

    One row per person, employer and calendar year paid $100,000 or more. The
    threshold has never been indexed to inflation. A person with two employers
    appears twice, and identical rows are kept: they are common names on the
    same salary grid (e.g. two teachers), not repeated records.
    """
    files = salary_files()
    if not files:
        print("note    ontario.public_salaries: no files, skipped")
        return
    # Kept only while loading: core.public_salaries has the same rows and columns.
    con.execute("DROP TABLE IF EXISTS raw.ontario_public_salaries")
    create_table(con, "temp.salary_list", SALARY_COLUMNS, salary_rows(files))
    replace_source(
        con,
        "core.public_salaries",
        "ontario.public_salaries",
        f"""
        SELECT 'ontario' AS level, year, {SALARY_SECTOR_SQL} AS sector, employer,
               last_name, first_name, job_title, salary, benefits, source_file
        FROM temp.salary_list
        -- The 2001 file repeats 110 Cancer Care Ontario employees in full.
        QUALIFY NOT (year = 2001 AND employer = 'Cancer Care Ontario')
             OR row_number() OVER (PARTITION BY year, employer, last_name, first_name,
                                                job_title, salary, benefits) = 1
    """,
    )
    con.execute("DROP TABLE temp.salary_list")


# --- Public Accounts: ministry statements -------------------------------------

STATEMENT_FIELDS = {
    # field -> words in the published header; the first match wins
    "fiscal_year": ("year",),
    "amount": ("amount",),
    "organization": ("ministry", "organization"),
    "expenditure_category": ("expenditure category", "budget category"),
    "activity": ("activity", "program component"),
    "program": ("program",),
    "sub_item": ("sub item", "sub-item", "voted item"),
    "standard_account": ("standard account", "expense type"),
    "account_details": ("account details", "expense detail"),
    "revenue_type": ("revenue type",),
    "revenue_detail": ("revenue detail",),
}
STATEMENT_COLUMNS = {
    **{field: "DOUBLE" if field == "amount" else "VARCHAR" for field in STATEMENT_FIELDS},
    "source_file": "VARCHAR",
}


def blank_filler(text):
    """The publisher writes "No Value" (any case) in empty cells."""
    return "" if text.lower() == "no value" else text


def match_fields(header, fields):
    """Field name (or None) for each published column header."""
    return [
        next(
            (field for field, words in fields.items() if any(word in clean(cell).lower() for word in words)),
            None,
        )
        for cell in header
    ]


def statement_rows(path):
    header, *rows = read_csv_rows(path)
    names = match_fields(header, STATEMENT_FIELDS)
    if not {"fiscal_year", "amount", "organization"} <= set(names):
        raise ValueError(f"{path.name}: unrecognized columns {header}")
    for row in rows:
        record = dict(zip(names, map(clean, row), strict=False))
        if not record.get("organization"):
            continue
        values = {k: blank_filler(v) for k, v in record.items()}
        if "expenditure_category" not in values and "revenue_type" not in values:
            # 2016-17 has no such column; the file name says which schedule it is.
            name = path.name.lower()
            values["expenditure_category"] = (
                "Capital Assets"
                if "capital_assets" in name
                else "Operating Assets"
                if re.search("operating.?assets", name)
                else "Expense"
            )
        values["amount"] = money(values["amount"])
        # 2014-15 is labelled "2014-2015".
        values["fiscal_year"] = re.sub(r"^(\d{4})-\d\d(\d\d)$", r"\1-\2", values["fiscal_year"])
        yield [*(values.get(field) for field in STATEMENT_FIELDS), path.name]


def load_ministry_statements(con):
    """Public Accounts of Ontario: Ministry Statements and Schedules (audited).

    One row per ministry, program, activity and account for a fiscal year.
    There are no total rows and no budget figures. Expense rows go to core as
    measure 'actual', revenue rows as measure 'revenue'. "Recoveries" are
    negative on purpose: they remove costs charged to another program.

    Operating and capital *assets* (loans, prepaid amounts, purchases of
    buildings and equipment) stay in raw.ontario_ministry_statements only: they
    are balance-sheet items whose cost reaches expense later as amortization.
    """
    files = raw_files("ontario_open_data", "public_accounts_ministry_statements", "**/*.csv")
    if not files:
        print("note    ontario.ministry_statements: no files, skipped")
        return
    create_table(
        con,
        "raw.ontario_ministry_statements",
        STATEMENT_COLUMNS,
        (row for path in files for row in statement_rows(path)),
    )
    replace_source(
        con,
        "core.spending",
        "ontario.ministry_statements",
        """
        SELECT 'ontario' AS level, fiscal_year, 'year' AS grain,
               make_date(left(fiscal_year, 4)::INT, 4, 1) AS period_start,
               make_date(left(fiscal_year, 4)::INT + 1, 3, 31) AS period_end,
               organization, program,
               -- One spelling per account; case and wording vary by year.
               CASE
                   WHEN account ILIKE 'Government of Canada' THEN 'Government of Canada'
                   WHEN account ILIKE 'Recover%prior year%' THEN 'Recovery of prior years'' expenditures'
                   WHEN account ILIKE 'Reimbursement%' THEN 'Reimbursements of expenditures'
                   WHEN account ILIKE 'Transportation and communication%' THEN 'Transportation and communication'
                   WHEN account ILIKE 'Other transaction%' THEN 'Other transactions'
                   ELSE upper(left(account, 1)) || lower(substr(account, 2))
               END AS category,
               measure, amount, source_file
        FROM (
            SELECT *, coalesce(revenue_type, standard_account) AS account,
                   CASE WHEN revenue_type IS NOT NULL THEN 'revenue' ELSE 'actual' END AS measure
            FROM raw.ontario_ministry_statements
            WHERE revenue_type IS NOT NULL OR expenditure_category ILIKE '%Expense'
            -- If a year's schedule was re-issued under a new file name ("-v2"),
            -- use one file only.
            QUALIFY source_file = max(source_file) OVER (
                PARTITION BY fiscal_year, revenue_type IS NOT NULL, lower(expenditure_category))
        )
        WHERE amount <> 0
    """,
    )


# --- Public Accounts: detailed schedule of payments ----------------------------

PAYMENT_FIELDS = {
    "amount": ("amount",),
    "organization": ("ministry",),
    "category": ("category",),
    "payment_detail": ("payment detail",),
    "recipient": ("recipient",),
    "statutory": ("statutory",),
    "legislature_role": ("role in legislature",),
    "additional_detail": ("additional detail",),
}
PAYMENT_COLUMNS = {
    "fiscal_year": "VARCHAR",
    **{field: "DOUBLE" if field == "amount" else "VARCHAR" for field in PAYMENT_FIELDS},
    "source_file": "VARCHAR",
}


def payments_fiscal_year(path, rows):
    """The files have no year column, so the year comes from the file name.

    2024-25 is published under a random id; there it is read from the periods
    given for ministers' salaries ("April 1, 2024 To March 31, 2025").
    """
    in_name = re.search(r"(?<![0-9a-f])20\d\d-\d\d(?![0-9a-f])", path.name)
    if in_name:
        return in_name[0]
    periods = re.findall(r"April 1, (20\d\d) To March 31, 20(\d\d)", "\n".join(map(" ".join, rows)))
    if not periods:
        raise ValueError(f"{path.name}: cannot tell the fiscal year")
    return "-".join(max(set(periods), key=periods.count))


def payment_rows(path):
    header, *rows = read_csv_rows(path)
    names = match_fields(header, PAYMENT_FIELDS)
    if not {"amount", "organization", "category", "recipient"} <= set(names):
        raise ValueError(f"{path.name}: unrecognized columns {header}")
    fiscal_year = payments_fiscal_year(path, rows)
    for row in rows:
        record = {k: blank_filler(clean(v)) for k, v in zip(names, row, strict=False)}
        if not any(record.values()):
            continue
        record["amount"] = money(record["amount"])
        # Some names keep the printed table's dot leaders ("Board………….").
        record["recipient"] = without_markup(re.sub(r"\s*\u2026+\.?$", "", record["recipient"]))
        yield [fiscal_year, *(record.get(field) for field in PAYMENT_FIELDS), path.name]


def load_payments(con):
    """Public Accounts of Ontario: Detailed Schedule of Payments.

    One row per ministry, payment category and payee for a fiscal year, in
    dollars (cash paid, so totals differ from expense in the ministry
    statements). Only payees over a yearly threshold are named; the rest are
    single "Accounts Under $50,000" style rows, kept so that totals hold.

    payment_type: 'transfer' is transfer payments, including those required by
    statute; 'vendor' is "Other Payments" (purchases of goods and services) and
    temporary-help agencies; 'other' is travel, benefits, politicians'
    salaries, pensions, loans, debt interest and election payments.
    """
    files = raw_files("ontario_open_data", "public_accounts_payments", "**/*.csv")
    if not files:
        print("note    ontario.payments: no files, skipped")
        return
    create_table(
        con, "raw.ontario_payments", PAYMENT_COLUMNS, (row for path in files for row in payment_rows(path))
    )
    # "Note: ... Restated By Committee" rows repeat the committee travel listed
    # just above them.
    replace_source(
        con,
        "core.payments",
        "ontario.payments",
        f"""
        SELECT 'ontario' AS level, fiscal_year,
               make_date(left(fiscal_year, 4)::INT, 4, 1) AS period_start,
               make_date(left(fiscal_year, 4)::INT + 1, 3, 31) AS period_end,
               organization, payment_detail AS program, {stated_name("recipient")} AS payee,
               {name_kind("recipient")} AS payee_name_kind,
               CASE
                   WHEN category ILIKE 'Transfer Payment%' THEN 'transfer'
                   WHEN category ILIKE 'Statutory%' AND payment_detail ILIKE 'Transfer Payment%' THEN 'transfer'
                   -- Not purchases, though filed under "Other Payments": loans
                   -- in all years, and until 2019-20 also debt interest and
                   -- teachers' pensions. 2017-18 gives no payment detail, so
                   -- the payee has to identify them.
                   WHEN payment_detail ILIKE 'Treasury Program%' OR payment_detail ILIKE 'Loans Receivable%'
                     OR recipient ILIKE 'Interest On Ontario Securities%'
                     OR recipient ILIKE 'Canada Pension Plan Investment Board%'
                     OR recipient ILIKE 'Ontario Electricity Financial Corp%'
                     OR recipient ILIKE 'Ontario Teachers%Pension Plan%' THEN 'other'
                   WHEN category ILIKE 'Other Payment%' OR concat(category, payment_detail) ILIKE '%Temporary Help%' THEN 'vendor'
                   ELSE 'other'
               END AS payment_type,
               amount, source_file
        FROM raw.ontario_payments
        WHERE category NOT ILIKE 'Note:%' AND amount IS NOT NULL
        -- One file per year, in case a year is re-issued under a new name.
        QUALIFY source_file = max(source_file) OVER (PARTITION BY fiscal_year)
    """,
    )


# --- Financial Accountability Office: quarterly spending ----------------------

FAO_COLUMNS = {
    "fiscal_year": "VARCHAR",
    "as_of_quarter": "INTEGER",
    "fao_sector": "VARCHAR",
    "organization": "VARCHAR",
    "program": "VARCHAR",
    "is_ministry_total": "BOOLEAN",
    "plan": "DOUBLE",
    "revised_plan": "DOUBLE",
    "q1": "DOUBLE",
    "q2": "DOUBLE",
    "q3": "DOUBLE",
    "q4": "DOUBLE",
    "spending_to_date": "DOUBLE",
    "source_file": "VARCHAR",
}


def fao_layout(header):
    """Column positions in an FAO table; every edition orders them differently."""
    layout = {}
    for index, cell in enumerate(header):
        name = clean(cell).lower()
        quarter = re.match(r"q([1-4]) spending$", name)
        if quarter:
            layout[f"q{quarter[1]}"] = index
        elif name == "sector":
            layout["sector"] = index
        elif "program" in name:
            layout["program"] = index
        elif "share" in name or " vs " in name or "adjustment" in name or "change" in name:
            continue
        elif name.startswith("revised"):
            layout["revised_plan"] = index
        elif re.search(r"spending plan|budget$", name):
            layout["plan"] = index
        elif "actual" in name or "unaudited" in name:
            layout["spending_to_date"] = index
    return layout


def fao_rows(path):
    """Program and ministry-total rows of one FAO workbook."""
    sheet = openpyxl.load_workbook(path, data_only=True).worksheets[0]
    rows = list(sheet.iter_rows(values_only=True))
    fiscal_year = first_match(r"20\d\d-\d\d", clean(rows[0][0]))
    header_at = next(
        i for i, row in enumerate(rows) if any(clean(cell) in ("Program", "Ministry/Program") for cell in row)
    )
    layout = fao_layout(rows[header_at])
    quarters = [q for q in ("q1", "q2", "q3", "q4") if q in layout]
    # The 2019-20 workbook gives the full year only.
    as_of = len(quarters) or 4

    organization = None
    for row in rows[header_at + 1 :]:
        label = clean(row[layout["program"]])
        value = {k: row[i] for k, i in layout.items() if k not in ("sector", "program")}
        value = {k: v if isinstance(v, (int, float)) else None for k, v in value.items()}
        if not label or label.startswith(("Note:", "Source:")):
            continue
        is_total = label == "Ministry Total"
        if value["plan"] is None and all(value.get(k) is None for k in (*quarters, "spending_to_date")):
            # A ministry heading. Drop the "(OMAFRA)" suffix some years add.
            organization = re.sub(r"\s*\([A-Z]+\)$", "", label)
            continue
        yield [
            fiscal_year,
            as_of,
            clean(row[layout["sector"]]) if "sector" in layout else None,
            organization or label,
            label,
            is_total,
            value["plan"],
            value.get("revised_plan"),
            *(value.get(q) for q in ("q1", "q2", "q3", "q4")),
            value.get("spending_to_date"),
            path.name,
        ]
        if is_total:
            # Lines after a ministry's total (interest on debt, contingency
            # fund) stand alone unless a new heading follows.
            organization = None


def load_fao_spending(con):
    """FAO Expenditure Monitor: unaudited spending by ministry and program.

    Each workbook has one row per program with separate columns for each
    quarter's own spending (not cumulative) and the year's plan, in dollars.
    Later editions repeat and may restate earlier quarters, so only the last
    edition of each fiscal year goes to core; all editions are kept in
    raw.ontario_fao_spending, along with the revised (in-year adjusted) plan
    and the FAO's own sector labels.

    Core rows: measure 'actual', grain 'quarter'; and measure 'budget', grain
    'year', for the original spending plan (it is not split by quarter).
    2019-20 has no quarterly figures and stays in the raw table.

    Scope change: from 2024-25 the figures are consolidated, i.e. they include
    hospitals, school boards, colleges, children's aid societies and agencies.
    Earlier years are ministry spending only and are not comparable.
    """
    files = raw_files("page_links", "fao_expenditure_monitor", "*.xlsx")
    if not files:
        print("note    ontario.fao_spending: no files, skipped")
        return
    # Keyed by the fiscal year and quarter stated inside the workbook, so an
    # edition saved twice under different file names is loaded once.
    editions = {}
    for path in files:
        rows = list(fao_rows(path))
        editions[tuple(rows[0][:2])] = rows
    create_table(
        con, "raw.ontario_fao_spending", FAO_COLUMNS, (row for rows in editions.values() for row in rows)
    )
    # Ministry totals repeat their programs, except for offices published as a
    # total only (Premier, Lieutenant Governor).
    con.execute("""
        CREATE OR REPLACE TEMP TABLE fao_latest AS
        SELECT *, left(fiscal_year, 4)::INT AS start_year
        FROM raw.ontario_fao_spending AS r
        WHERE as_of_quarter = (SELECT max(as_of_quarter) FROM raw.ontario_fao_spending
                               WHERE fiscal_year = r.fiscal_year)
          AND fiscal_year <> '2019-20'
    """)
    replace_source(
        con,
        "core.spending",
        "ontario.fao_spending",
        """
        WITH detail AS (
            SELECT * REPLACE (CASE WHEN is_ministry_total THEN NULL ELSE program END AS program)
            FROM fao_latest AS f
            WHERE NOT is_ministry_total OR NOT EXISTS (
                SELECT 1 FROM fao_latest AS p
                WHERE p.fiscal_year = f.fiscal_year AND p.organization = f.organization
                  AND NOT p.is_ministry_total)
        ), quarters AS (
            UNPIVOT detail ON q1, q2, q3, q4 INTO NAME quarter VALUE amount
        )
        SELECT 'ontario' AS level, fiscal_year, 'quarter' AS grain, 'actual' AS measure,
               make_date(start_year, 4, 1) + to_months(3 * (right(quarter, 1)::INT - 1)) AS period_start,
               make_date(start_year, 4, 1) + to_months(3 * right(quarter, 1)::INT) - INTERVAL 1 DAY AS period_end,
               organization, program, amount, source_file
        FROM quarters WHERE amount <> 0
        UNION ALL BY NAME
        SELECT 'ontario' AS level, fiscal_year, 'year' AS grain, 'budget' AS measure,
               make_date(start_year, 4, 1) AS period_start,
               make_date(start_year + 1, 3, 31) AS period_end,
               organization, program, plan AS amount, source_file
        FROM detail WHERE plan <> 0
    """,
    )


# --- Ontario Builds -----------------------------------------------------------

BUILDS_COLUMNS = (
    "category",
    "supporting_ministry",
    "community",
    "project",
    "status",
    "target_completion_date",
    "description",
    "result",
    "area",
    "region",
    "address",
    "postal_code",
    "highway_transit_line",
    "estimated_total_budget",
    "municipal_funding",
    "provincial_funding",
    "federal_funding",
    "other_funding",
    "website",
    "latitude",
    "longitude",
)


def load_ontario_builds(con):
    """Ontario Builds: provincially funded infrastructure projects.

    One row per project, from the combined "all" file only (the per-category
    files repeat the same projects). No project ID is published. The funding
    columns are Yes flags, not amounts, so Ontario's own share is unknown.
    """
    files = [
        p
        for p in raw_files("ontario_open_data", "ontario_builds", "**/*.csv")
        if re.search(r"(^|[-_])all([-_.]|$)", p.name.lower())
    ]
    if not files:
        print("note    ontario.ontario_builds: combined file not found, skipped")
        return
    # File names end in the publication date, so the last one is the newest.
    path = files[-1]
    header, *rows = read_csv_rows(path)
    names = [re.sub(r"[^a-z]+", "_", cell.lower()).strip("_") for cell in header]
    records = (
        dict(zip(names, map(clean, row), strict=False)) for row in rows if any(cell.strip() for cell in row)
    )
    create_table(
        con,
        "raw.ontario_builds",
        dict.fromkeys((*BUILDS_COLUMNS, "source_file"), "VARCHAR"),
        ([*(record.get(name, "") for name in BUILDS_COLUMNS), path.name] for record in records),
    )
    # Completion dates are "19-Aug" (August 2019; a spreadsheet turned "Aug-19"
    # around), "Sep-31" (September 2031) or a bare year. The last day of the
    # month or year is used; "2028-2029" and "To Be Determined" become NULL.
    # A budget of 0 means not published (e.g. projects still in planning).
    replace_source(
        con,
        "core.infrastructure_projects",
        "ontario.ontario_builds",
        """
        SELECT 'ontario' AS level, project AS title, category, supporting_ministry AS organization,
               community AS municipality, status,
               coalesce(last_day(try_strptime(target_completion_date, ['%y-%b', '%b-%y'])::DATE),
                        last_day(try_strptime(target_completion_date || '-12', '%Y-%m')::DATE)) AS end_date,
               try_cast(latitude AS DOUBLE) AS latitude, try_cast(longitude AS DOUBLE) AS longitude,
               nullif(try_cast(regexp_replace(estimated_total_budget, '[$, ]', '', 'g') AS DOUBLE), 0) AS total_cost,
               source_file
        FROM raw.ontario_builds
    """,
    )


# --- CIHI health spending -----------------------------------------------------

CIHI_COLUMNS = {
    "year": "INTEGER",
    "is_forecast": "BOOLEAN",
    "payer": "VARCHAR",
    "use_of_funds": "VARCHAR",
    "is_total": "BOOLEAN",
    "current_dollars": "DOUBLE",
    "current_dollars_per_capita": "DOUBLE",
    "constant_2010_dollars": "DOUBLE",
    "constant_2010_dollars_per_capita": "DOUBLE",
    "source_file": "VARCHAR",
}


def load_cihi_health(con):
    """CIHI National Health Expenditure Trends, open-data table O.1, Ontario.

    One row per year, payer and use of funds (hospitals, physicians, drugs...),
    1975 onward; the last two years are CIHI forecasts. Raw only: this is the
    same money as the health ministry's spending, seen by function. Payer
    'Public' already contains 'Provincial Government', and rows flagged
    is_total ('Sub-Total', 'Total') contain the others.
    """
    archives = raw_files("page_links", "cihi_health_spending", "nhex-*-en.zip")
    if not archives:
        print("note    ontario.cihi_health: no files, skipped")
        return
    archive = archives[-1]
    with zipfile.ZipFile(archive) as bundle:
        name = next(n for n in bundle.namelist() if "open-data" in n)
        book = openpyxl.load_workbook(io.BytesIO(bundle.read(name)), read_only=True)
    rows = (
        [
            row[0],
            row[1] == "f",
            row[3],
            row[4],
            row[4] in ("Sub-Total", "Total"),
            # An em dash means no data.
            *(v if isinstance(v, (int, float)) else None for v in row[5:9]),
            f"{archive.name}/{name}",
        ]
        for row in book["Table O.1"].iter_rows(values_only=True)
        if row[2] == "Ontario"
    )
    create_table(con, "raw.cihi_ontario_health_spending", CIHI_COLUMNS, rows)


# --- Financial Information Return: City of Toronto ----------------------------

FIR_COLUMNS = {
    "year": "INTEGER",
    "function_group": "VARCHAR",
    "function": "VARCHAR",
    "is_group_total": "BOOLEAN",
    "expense_type": "VARCHAR",
    "is_expense_total": "BOOLEAN",
    "amount": "DOUBLE",
    "line_code": "VARCHAR",
    "source_file": "VARCHAR",
}
FIR_TORONTO = "20002"
# Schedule 40 columns: 1-6 and 16 (amortization, from 2009) are expense types
# that add up to column 7. The others only move costs between functions.
FIR_EXPENSE_COLUMNS = {"01", "02", "03", "04", "05", "06", "16"}
FIR_TOTAL_COLUMN = "07"


def fir_rows(archive):
    """Toronto's schedule 40 cells from one year's all-municipality file."""
    with zipfile.ZipFile(archive) as bundle:
        name = next(n for n in bundle.namelist() if n.lower().endswith(".csv"))
        # Over 100 MB a year, so lines are filtered before CSV parsing.
        with bundle.open(name) as handle:
            lines = [line for line in handle if b"slc.40X" in line and FIR_TORONTO.encode() in line]
    text = b"".join(lines).decode("cp1252", errors="replace")
    cells = []
    for row in csv.reader(io.StringIO(text)):
        # e.g. "slc.40X.L0410.C01.03": line 0410 (fire), column 03 (materials)
        code = re.fullmatch(r"slc\.40X\.L(\d{4})\.C01\.(\w\w)", row[14])
        if (
            row[3].strip() == FIR_TORONTO
            and code
            and row[16].strip()
            and (code[2] in FIR_EXPENSE_COLUMNS or code[2] == FIR_TOTAL_COLUMN)
        ):
            cells.append((int(row[0]), code[1], clean(row[12]), code[2], clean(row[13]), float(row[16])))

    # Lines run in groups of a hundred ("04.." is protection) that end in a
    # "..99" total; line 9910 is the grand total. A group published as its
    # total only (social housing before 2009) has no detail to double-count.
    group_names = {line[:2]: label for _, line, label, *_ in cells if line.endswith("99")}
    detailed = {line[:2] for _, line, *_ in cells if not line.endswith("99")}
    for year, line, label, column, expense_type, amount in cells:
        is_total = line == "9910" or (line.endswith("99") and line[:2] in detailed)
        yield [
            year,
            group_names.get(line[:2], label),
            label,
            is_total,
            expense_type,
            column == FIR_TOTAL_COLUMN,
            amount,
            line,
            archive.name,
        ]


def load_fir_toronto(con):
    """Financial Information Return, schedule 40: Toronto's operating expenses.

    One row per year, function (fire, transit, libraries...) and expense type,
    in dollars, from the return every Ontario municipality files. Raw only: it
    is the same money as the city's own budget data. To add rows up, keep
    NOT is_group_total AND NOT is_expense_total. From 2009 the figures follow
    full accrual accounting and include amortization.
    """
    archives = raw_files("page_links", "ontario_fir", "fir_data_*.zip")
    if not archives:
        print("note    ontario.fir_toronto: no files, skipped")
        return
    create_table(
        con,
        "raw.ontario_fir_toronto_expenses",
        FIR_COLUMNS,
        (row for archive in archives for row in fir_rows(archive)),
    )


LOADERS = {
    "public_salaries": load_public_salaries,
    "ministry_statements": load_ministry_statements,
    "payments": load_payments,
    "fao_spending": load_fao_spending,
    "ontario_builds": load_ontario_builds,
    "cihi_health": load_cihi_health,
    "fir_toronto": load_fir_toronto,
}
