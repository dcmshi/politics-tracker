"""Loaders for the City of Toronto open data files (data/raw/toronto_open_data/).

The portal's CSV exports share two quirks: the header line ends in CRLF while
the data lines end in LF, and missing values are often the literal text "None".
Older datasets are Excel workbooks (.xls and .xlsx) whose layout changes from
year to year; those are read in Python and passed to DuckDB as plain rows.
"""

import calendar
import csv
import io
import re
import tempfile
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from python_calamine import CalamineWorkbook, SheetVisibleEnum

from ingest.common import first_match, made_by_another, note_input, raw_files, replace_source, sql_path
from ingest.names import stated_name

SPIDER = "toronto_open_data"

# The 25 wards in use since December 2018, in ward-number order. Grant files spell them several ways.
WARDS = [
    "Etobicoke North",
    "Etobicoke Centre",
    "Etobicoke-Lakeshore",
    "Parkdale-High Park",
    "York South-Weston",
    "York Centre",
    "Humber River-Black Creek",
    "Eglinton-Lawrence",
    "Davenport",
    "Spadina-Fort York",
    "University-Rosedale",
    "Toronto-St. Paul's",
    "Toronto Centre",
    "Toronto-Danforth",
    "Don Valley West",
    "Don Valley East",
    "Don Valley North",
    "Willowdale",
    "Beaches-East York",
    "Scarborough Southwest",
    "Scarborough Centre",
    "Scarborough-Agincourt",
    "Scarborough North",
    "Scarborough-Guildwood",
    "Scarborough-Rouge Park",
]


def csv_files(name, pattern="*.csv"):
    """Files of one dataset, or an empty list and a printed note if there are none."""
    files = raw_files(SPIDER, name, pattern)
    if not files:
        print(f"note: no files matching {pattern} in {SPIDER}/{name}, skipped")
    return files


def read_csv(files):
    """SQL table function reading portal CSVs as text, plus a source_file column."""
    paths = ", ".join(sql_path(f) for f in files)
    # strict_mode is off only because of the mixed line endings described above.
    return (
        f"read_csv([{paths}], header=true, strict_mode=false, delim=',', quote='\"', "
        "escape='\"', nullstr=['', 'None'], all_varchar=true, union_by_name=true, "
        "filename='source_path')"
    )


FILE_NAME = "parse_filename(source_path) AS source_file"


def open_workbook(content):
    """Open an Excel file given as bytes; .xls and .xlsx are told apart by content."""
    return CalamineWorkbook.from_filelike(io.BytesIO(content))


def sheet_rows(workbook, sheet):
    """All rows of a sheet, padded to equal width; empty cells are ''."""
    rows = workbook.get_sheet_by_name(sheet).to_python(skip_empty_area=False)
    width = max(map(len, rows), default=0)
    return [row + [""] * (width - len(row)) for row in rows]


def text(cell):
    """A cell as trimmed text; whole numbers lose Excel's '.0'."""
    if isinstance(cell, float) and cell.is_integer():
        return str(int(cell))
    return " ".join(str(cell).split())


def is_number(cell):
    return isinstance(cell, (int, float)) and not isinstance(cell, bool)


def table_from_rows(con, table, columns, rows):
    """Create a table from Python rows. ``columns`` maps names to SQL types.

    The rows go through a temporary CSV file, which is far faster than
    executemany and, unlike data frames, needs no extra packages.
    """
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "rows.csv"
        with path.open("w", encoding="utf-8", newline="") as file:
            csv.writer(file).writerows(rows)
        types = ", ".join(f"'{name}': '{kind}'" for name, kind in columns.items())
        con.execute(f"""
            CREATE OR REPLACE TABLE {table} AS
            SELECT * FROM read_csv({sql_path(path)}, header=false, delim=',', quote='"', escape='"',
                                   nullstr='', columns={{{types}}})
        """)


def number(column):
    """SQL for a published amount such as '$1,234.50 CAD'; NULL if not one number."""
    cleaned = f"regexp_replace({column}, '^\\s*S?\\$|CAD|[\\s,$]', '', 'g')"
    return f"try_cast({cleaned} AS DOUBLE)"


def division_name(column):
    """SQL for a division's usual spelling: '&' for 'and', and lost apostrophes put back.

    The contract and grant lists write "City Clerks Office", "Children?s Services"
    and "Information and Technology" beside the usual names.
    """
    name = f"replace(replace(trim({column}), ' and ', ' & '), 'Long Term', 'Long-Term')"
    return f"regexp_replace({name}, '\\b(Children|Clerk|Manager)[^\\w\\s]?s\\b', '\\1''s')"


def repair_text(value):
    """Undo UTF-8 text that the publisher re-encoded as Windows-1252 ('BailÃ£o')."""
    try:
        # Bytes with no Windows-1252 character come through as the same code point.
        raw = b"".join(
            ch.encode("latin-1") if 0x80 <= ord(ch) <= 0x9F else ch.encode("cp1252") for ch in value
        )
        return raw.decode("utf-8")
    except UnicodeError:
        return value  # already correct text


def find_text_repairs(con, files, columns):
    """List the double-encoded values of some columns, with their repaired text."""
    query = " UNION ".join(
        f"SELECT {column} FROM {read_csv(files)} WHERE {column} SIMILAR TO '.*[ÃÂâ].*'" for column in columns
    )
    values = [row[0] for row in con.execute(query).fetchall()]
    con.execute("CREATE OR REPLACE TEMP TABLE text_repairs (published VARCHAR, repaired VARCHAR)")
    if values:
        con.executemany("INSERT INTO text_repairs VALUES (?, ?)", [[v, repair_text(v)] for v in values])


def repaired(column):
    """SQL for a trimmed column, using the text_repairs entry where there is one."""
    return f"trim(coalesce((SELECT repaired FROM text_repairs WHERE published = {column}), {column}))"


def load_council_votes(con):
    """City Council and committee votes: one CSV per term, one row per member per vote.

    Dates are blank for nearly all City Council votes before November 2022. Where the item's number
    names the meeting that voted, the vote gets that meeting's days. An item that came from a
    committee was probably voted on at the next council meeting; that is kept apart, as likely_date.
    Both come from raw.toronto_item_meetings, made by apis.toronto_meetings.
    """
    files = csv_files("council_voting_record")
    if not files:
        return
    schedules = csv_files("council_meeting_schedule")
    note_input(SPIDER, "council_declared_interests")  # which helps to tell the committees' codes apart
    find_text_repairs(
        con, files, ['"First Name"', '"Last Name"', '"Agenda Item Title"', '"Vote Description"']
    )
    # The files have no vote number. A vote is identified by its item, committee,
    # time, motion, description and result. Where all of those repeat (the same
    # motion voted on twice), a member's second row belongs to the second vote.
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE toronto_ballots AS
        WITH rows AS (
            SELECT CAST(_id AS INTEGER) AS row_id, Term AS term, trim(Committee) AS committee,
                   {repaired('"First Name"')} || ' ' || {repaired('"Last Name"')} AS person_name,
                   "Date/Time" AS voted_at, "Agenda Item #" AS agenda_item,
                   {repaired('"Agenda Item Title"')} AS title, "Motion Type" AS motion_type,
                   Vote AS vote, Result AS result, {repaired('"Vote Description"')} AS description,
                   md5(concat_ws('|', Committee, "Date/Time", "Motion Type", "Vote Description", Result)) AS motion_key,
                   {FILE_NAME}
            FROM {read_csv(files)}
        ), numbered AS (
            SELECT *, row_number() OVER (
                PARTITION BY term, agenda_item, motion_key, person_name ORDER BY row_id) AS repeat_number
            FROM rows
        )
        SELECT *, concat(term, '/', agenda_item, '/', left(motion_key, 12), '-', repeat_number) AS vote_id
        FROM numbered
    """)
    meetings = "raw.toronto_item_meetings"
    if not schedules or not made_by_another(con, meetings):
        print("note: the council's meetings are not loaded, so undated votes stay without a date")
        meetings = """(SELECT NULL AS term, NULL AS body, NULL AS agenda_item, NULL AS basis,
                              NULL::DATE AS first_day, NULL::DATE AS last_day WHERE false)"""
    # Result reads 'Carried, 25-1' (yes-no). Those counts are used because on boards
    # and some committees they include citizen members, who have no ballot rows.
    replace_source(
        con,
        "core.votes",
        "toronto.council_votes",
        f"""
        WITH voted AS (
            SELECT vote_id, min(committee) AS body, min(term) AS session, min(agenda_item) AS agenda_item,
                   try_cast(left(min(voted_at), 10) AS DATE) AS published,
                   concat_ws(' - ', min(title), min(motion_type)) AS subject,
                   min(result) AS result, min(source_file) AS source_file
            FROM toronto_ballots GROUP BY vote_id
        ), dated AS (  -- a published date wins
            SELECT v.*, CASE WHEN published IS NULL THEN m.basis END AS basis, m.first_day,
                   nullif(m.last_day, m.first_day) AS later_day
            FROM voted v LEFT JOIN {meetings} m
                ON (m.term, m.body, m.agenda_item) = (v.session, v.body, v.agenda_item)
        )
        SELECT 'toronto' AS level, vote_id, body, session,
               coalesce(published, CASE WHEN basis = 'meeting' THEN first_day END) AS vote_date,
               CASE WHEN basis = 'meeting' THEN later_day END AS vote_date_end,
               CASE WHEN basis = 'next_council_meeting' THEN first_day END AS likely_date,
               CASE WHEN basis = 'next_council_meeting' THEN later_day END AS likely_date_end,
               basis AS date_found_by,
               subject, regexp_extract(result, '^([^,]+)', 1) AS result,
               CAST(regexp_extract(result, '(\\d+)-(\\d+)', 1) AS INTEGER) AS yeas,
               CAST(regexp_extract(result, '(\\d+)-(\\d+)', 2) AS INTEGER) AS nays, source_file
        FROM dated
    """,
    )
    # 'Absent(Interest Declared)' is a declared conflict, not a missed vote.
    replace_source(
        con,
        "core.vote_ballots",
        "toronto.council_votes",
        """
        SELECT 'toronto' AS level, vote_id, person_name,
               CASE vote WHEN 'Yes' THEN 'yes' WHEN 'No' THEN 'no' WHEN 'Absent' THEN 'absent'
                         ELSE 'other' END AS ballot,
               source_file
        FROM toronto_ballots
    """,
    )
    # Vote details core.votes has no column for. agenda_year is the only time
    # marker for undated votes; the first meetings of a term carry next year's.
    con.execute("""
        CREATE OR REPLACE TABLE raw.toronto_vote_details AS
        SELECT vote_id, min(agenda_item) AS agenda_item,
               try_cast(left(min(agenda_item), 4) AS INTEGER) AS agenda_year,
               min(motion_type) AS motion_type, min(description) AS description,
               min(result) AS published_result
        FROM toronto_ballots GROUP BY vote_id
    """)
    con.execute("DROP TABLE toronto_ballots")


def office_expense_files():
    """(period label, rows) for every councillor office expense file; 2013 is separate."""
    for path in raw_files(SPIDER, "councillor_office_expenses", "*.zip"):
        with zipfile.ZipFile(path) as bundle:
            for name in sorted(bundle.namelist()):
                rows = list(csv.reader(io.StringIO(bundle.read(name).decode("latin-1"))))
                yield name, rows
    for path in raw_files(SPIDER, "councillor_office_expenses", "*.xls"):
        if "readme" not in path.name:
            yield path.name, sheet_rows(open_workbook(path.read_bytes()), "SQL Results")


def office_expense_rows():
    """One row per member, expense type and period, from the files that name members."""
    for file_name, rows in office_expense_files():
        year = int(first_match(r"20\d\d", file_name))
        period_end = f"{year}-03-31" if "q1" in file_name.lower() else f"{year}-12-31"
        header = [text(cell) for cell in rows[0]]
        # The 2008-2012 files leave the ward and member headings blank; the 2014
        # and 2015 files start with a row number.
        ward_column = header.index("WARD") if "WARD" in header else 0
        for row in rows[1:]:
            ward, member = text(row[ward_column]), text(row[ward_column + 1])
            if not member:  # the 'Grand Total' row
                continue
            if "Vacant" in member:
                member = None
            elif "," in member:
                last, first = member.split(",", 1)
                member = f"{first.strip()} {last}"
            for expense_type, amount in zip(header[ward_column + 2 :], row[ward_column + 2 :], strict=False):
                if expense_type != "Grand Total" and text(amount):
                    yield (member, ward, f"{year}-01-01", period_end, expense_type, float(amount), file_name)


def load_office_expenses(con):
    """Councillor and mayor office spending by expense type, 2008 to March 2016.

    One row per member, expense type and year (the 2016 file covers January to
    March). Recoveries and donations are published as negative amounts and kept.
    The 2013 CSV export lost the councillor and ward columns, and no other file
    covers 2013, so its person_name and district are NULL.
    """
    files = csv_files("councillor_office_expenses", "councillors-office-expenses-2013.csv")
    if not files:
        return
    table_from_rows(
        con,
        "raw.toronto_office_expenses",
        {
            "member": "VARCHAR",
            "ward": "VARCHAR",
            "period_start": "DATE",
            "period_end": "DATE",
            "expense_type": "VARCHAR",
            "amount": "DOUBLE",
            "source_file": "VARCHAR",
        },
        office_expense_rows(),
    )
    # In the 2013 file the last row is the total of the others.
    replace_source(
        con,
        "core.expenses",
        "toronto.office_expenses",
        f"""
        WITH rows_2013 AS (
            SELECT * EXCLUDE (source_path, "Grand Total"), {FILE_NAME} FROM {read_csv(files)}
            QUALIFY CAST(_id AS INTEGER) < max(CAST(_id AS INTEGER)) OVER ()
        ), combined AS (
            SELECT * FROM raw.toronto_office_expenses
            UNION ALL BY NAME
            SELECT DATE '2013-01-01' AS period_start, DATE '2013-12-31' AS period_end, expense_type,
                   CAST(amount AS DOUBLE) AS amount, source_file
            FROM (UNPIVOT rows_2013 ON COLUMNS(* EXCLUDE (_id, source_file))
                  INTO NAME expense_type VALUE amount)
        )
        SELECT 'toronto' AS level, member AS person_name,
               CASE WHEN ward = 'Mayor' THEN 'mayor' ELSE 'councillor' END AS role,
               CASE WHEN ward = 'Deputy Mayor' THEN ward END AS title,
               'Toronto City Council' AS organization,
               CASE WHEN ward LIKE 'Ward%' THEN ward END AS district,
               period_start, period_end, 'office' AS category, expense_type AS description,
               amount, source_file
        FROM combined
    """,
    )


def load_council_travel(con):
    """Council business travel: one row per member per year, 2016-2022.

    The file reuses the office-expense layout; only the travel column is ever filled.
    """
    files = csv_files("council_travel_expenses")
    if not files:
        return
    # The 2019 rows were published without a ward, shifting every value one column
    # left: the name sits under Ward and travel under Professional & Technical.
    # Names come as 'Last, First' and are turned round to match the voting record.
    replace_source(
        con,
        "core.expenses",
        "toronto.council_travel",
        f"""
        WITH rows AS (
            SELECT CAST(Year AS INTEGER) AS year,
                   CASE WHEN Year = '2019' THEN Ward ELSE Councillor END AS name,
                   CASE WHEN Year = '2019' THEN NULL ELSE Ward END AS ward,
                   CASE WHEN Year = '2019' THEN "Professional & Technical Services"
                        ELSE "Conferences & Office Travel" END AS amount,
                   {FILE_NAME}
            FROM {read_csv(files)}
        )
        SELECT 'toronto' AS level,
               trim(split_part(name, ',', 2)) || ' ' || trim(split_part(name, ',', 1)) AS person_name,
               CASE WHEN name = 'Tory, John' THEN 'mayor' ELSE 'councillor' END AS role,
               'Toronto City Council' AS organization,
               CASE WHEN ward <> 'Mayor' THEN 'Ward ' || ward END AS district,
               make_date(year, 1, 1) AS period_start, make_date(year, 12, 31) AS period_end,
               'travel' AS category, 'Council business travel' AS description,
               CAST(amount AS DOUBLE) AS amount, source_file
        FROM rows WHERE name NOT LIKE '%Vacant%'
    """,
    )


def load_pcards(con):
    """City purchasing-card transactions by staff, one row each. No cardholder names."""
    files = csv_files("pcard_expenditures")
    if not files:
        return
    # Four batches were published twice (May 2013, 2016, 2018, 2024), sometimes
    # with reworded purposes, so a repeated batch-transaction ID is one purchase.
    # One stray row holds only the letter 'S'. One refund has no transaction
    # date; its posting date is used. Refunds are negative and kept.
    con.execute(f"""
        CREATE OR REPLACE TABLE raw.toronto_pcard AS
        SELECT "Batch-Transaction ID" AS transaction_id, trim(Division) AS division,
               CAST(left(coalesce("Transaction Date", "Card Posting Dt"), 10) AS DATE) AS transaction_date,
               trim("Merchant Name") AS merchant, {number('"Transaction Amt."')} AS amount,
               trim("G/L Account Description") AS expense_type,
               trim("Merchant Type Description") AS merchant_type,
               nullif(trim("Purpose", ' *'), '') AS purpose, {FILE_NAME}
        FROM {read_csv(files)}
        WHERE "Batch-Transaction ID" IS NOT NULL
        QUALIFY row_number() OVER (
            PARTITION BY "Batch-Transaction ID", "Transaction Date", "Transaction Amt.", "Merchant Name"
            ORDER BY CAST(_id AS INTEGER)) = 1
    """)
    replace_source(
        con,
        "core.expenses",
        "toronto.pcards",
        """
        SELECT 'toronto' AS level, 'staff' AS role, division AS organization,
               transaction_date AS period_start, transaction_date AS period_end,
               'purchasing_card' AS category, concat_ws(' - ', merchant, purpose) AS description,
               amount, source_file
        FROM raw.toronto_pcard
    """,
    )


def load_awarded_contracts(con):
    """Contracts awarded through City solicitations; each row lists its winners as JSON."""
    files = csv_files("bids_awarded_contracts")
    if not files:
        return
    # - A solicitation with n winners is published n times, each time with all n.
    # - Since 2024 many awards appear twice in the list, spelled differently
    #   ('GIP PAVING INC' / 'GIP Paving Inc', '&' / 'AND'). Within one solicitation the same
    #   name start and the same amount to the dollar is one award; the earliest is kept.
    # - 'OTP' rows are the City selling recyclables, not buying.
    # - Newer rows give only the initial contract value. Zero means not stated.
    # - Amounts over $1B are typing errors: two are phone numbers (9054510208,
    #   4163927134), so they are set to NULL. So are entries that are not one number.
    replace_source(
        con,
        "core.contracts",
        "toronto.awarded_contracts",
        f"""
        WITH solicitations AS (
            SELECT *, unnest(CAST(CAST(Award AS JSON) ->> '$' AS JSON[])) AS winner, {FILE_NAME}
            FROM {read_csv(files)}
            WHERE "RFx (Solicitation) Type" <> 'OTP'
        ), awards AS (
            SELECT CAST(_id AS INTEGER) AS row_id, trim("Document Number") AS document_number,
                   {division_name("Division")} AS division, trim("Solicitation Document Description") AS description,
                   "RFx (Solicitation) Type" AS solicitation_type, "High Level Category" AS high_level_category,
                   trim(winner ->> 'Successful_Bidder') AS vendor,
                   CAST(coalesce(winner ->> 'Date_Awarded', winner ->> 'AwardedDate') AS DATE) AS award_date,
                   nullif({number("(winner ->> 'Award_Amount')")}, 0) AS award_amount,
                   nullif({number("(winner ->> 'Initial_Contract_Val')")}, 0) AS initial_value,
                   source_file
            FROM solicitations
        ), priced AS (
            SELECT *, CASE WHEN coalesce(award_amount, initial_value) < 1e9
                           THEN coalesce(award_amount, initial_value) END AS value
            FROM awards
            QUALIFY row_number() OVER (
                PARTITION BY document_number, round(value),
                             left(regexp_replace(lower(vendor), '\\band\\b|[^a-z0-9]', '', 'g'), 8)
                ORDER BY award_date, row_id) = 1
        )
        SELECT 'toronto' AS level, document_number AS contract_id, division AS organization,
               {stated_name("vendor")} AS vendor,
               description, award_date AS contract_date, value, initial_value AS original_value,
               'competitive' AS procurement_method, solicitation_type AS method_detail,
               CASE high_level_category WHEN 'Construction Services' THEN 'construction'
                    WHEN 'Professional Services' THEN 'services' ELSE 'other' END AS commodity_type,
               source_file
        FROM priced
    """,
    )


def load_non_competitive_contracts(con):
    """Contracts given without competition, with the City's stated reason."""
    files = csv_files("bids_non_competitive_contracts")
    if not files:
        return
    # A few rows are exact repeats. One amount is in US dollars, so its value is
    # NULL and the published wording goes in the description. Zero means not stated.
    # The list shares no IDs with the awarded-contracts file.
    replace_source(
        con,
        "core.contracts",
        "toronto.non_competitive_contracts",
        f"""
        SELECT DISTINCT 'toronto' AS level, trim("Workspace Number") AS contract_id,
               {division_name("Division")} AS organization, {stated_name('trim("Supplier Name")')} AS vendor,
               CASE WHEN "Contract Amount" LIKE '%USD%'
                    THEN 'Amount published as ' || trim("Contract Amount") END AS description,
               CAST("Contract Date" AS DATE) AS contract_date,
               nullif({number('"Contract Amount"')}, 0) AS value,
               'non_competitive' AS procurement_method, trim(Reason) AS method_detail, {FILE_NAME}
        FROM {read_csv(files)}
    """,
    )


def load_police_budget(con):
    """Toronto Police Service budget and actuals by command, 2016 onward.

    police_budget_by_command (2016-2025) and police_budget (2020+, by unit and cost
    element) give the same totals. raw.toronto_police_by_command takes the command
    file, whose command names are consistent across years, and the detailed files
    only for years it lacks. Unit-level detail is in raw.toronto_police_budget.

    Core gets only the actual spending: the police budget is already in core as
    part of the City's operating budget, and loading it twice would double it.
    """
    detail_files = csv_files("police_budget")
    command_files = csv_files("police_budget_by_command")
    if not detail_files or not command_files:
        return
    # In the 2023 file the category and cost-element code are swapped. Category
    # labels vary ('1-Salaries' / 'Salaries'), as do commands ('... (Command)').
    con.execute(f"""
        CREATE OR REPLACE TABLE raw.toronto_police_budget AS
        WITH rows AS (
            SELECT *, regexp_full_match(Feature_Category, '\\d+') AS swapped FROM {read_csv(detail_files)}
        )
        SELECT CAST(Fiscal_Year AS INTEGER) AS year, Budget_Type AS budget_type,
               regexp_replace(trim(Command_Name), ' \\(Command\\)$', '') AS command,
               trim(Unit_Name) AS unit,
               regexp_replace(CASE WHEN swapped THEN Cost_Element ELSE Feature_Category END, '^\\d-', '') AS category,
               CASE WHEN swapped THEN Feature_Category ELSE Cost_Element END AS cost_element,
               trim(Cost_Element_Long_Name) AS cost_element_name,
               {number("Amount")} AS amount, {FILE_NAME}
        FROM rows
    """)
    con.execute(f"""
        CREATE OR REPLACE TABLE raw.toronto_police_by_command AS
        WITH by_command AS (
            SELECT CAST(Year AS INTEGER) AS year, Type_of_Metric AS budget_type, trim(Command_Name) AS command,
                   Category AS category, {number("Amount")} AS amount, {FILE_NAME}
            FROM {read_csv(command_files)}
        )
        SELECT * FROM by_command
        UNION ALL
        SELECT year, budget_type, command, category, sum(amount) AS amount, source_file
        FROM raw.toronto_police_budget
        WHERE year NOT IN (SELECT year FROM by_command) AND category <> 'Not_Used'
        GROUP BY ALL
    """)
    # Gross spending, to compare with the operating budget's gross figures;
    # revenues (negative amounts) stay in the raw table.
    replace_source(
        con,
        "core.spending",
        "toronto.police_budget",
        """
        SELECT 'toronto' AS level, CAST(year AS VARCHAR) AS fiscal_year,
               make_date(year, 1, 1) AS period_start, make_date(year, 12, 31) AS period_end,
               'year' AS grain, 'Toronto Police Service' AS organization, command AS program,
               category, 'actual' AS measure, amount, source_file
        FROM raw.toronto_police_by_command
        WHERE budget_type = 'Actual Expenditures' AND category <> 'Revenues'
    """,
    )


def older_grant_rows():
    """Rows (year, division, program, recipient, ward, amount, file) from the 2010-2021 workbooks."""
    for path in raw_files(SPIDER, "community_grants", "*.xls*"):
        if "readme" in path.name:
            continue
        year = int(first_match(r"20\d\d", path.name))
        workbook = open_workbook(path.read_bytes())
        header, *rows = sheet_rows(workbook, workbook.sheet_names[0])
        header = [text(cell) for cell in header]
        total = next(
            i for i, name in enumerate(header) if name in ("Total Allocations", "Total Funding Amount")
        )
        for row in rows:
            cells = dict(zip(header, row, strict=False))
            recipient = text(cells["Organization"])
            if recipient in ("", "TOTAL ($)", "Number of Grants"):
                continue
            ward = text(cells["Ward"]).rstrip("*")  # '*' marks an organization with several wards
            if year >= 2018:  # one row per grant
                program = text(next(v for name, v in cells.items() if name.startswith("Funder")))
                grants = [(program, row[total])]
            else:  # one row per organization, one column per program
                grants = [
                    (program, amount)
                    for program, amount in zip(header[total + 1 :], row[total + 1 :], strict=False)
                    if is_number(amount)
                ]
                # A few organizations have a total but no program breakdown.
                if not grants:
                    grants = [(None, row[total])]
            # The 2018 file repeats some grants exactly; from 2018 '1 of 2' tells real pairs apart.
            for program, amount in grants:
                if not is_number(amount):  # the 2010-2013 files end with rows of footnotes
                    continue
                yield (
                    year,
                    text(cells.get("Division", "")),
                    program,
                    recipient,
                    ward,
                    amount,
                    text(cells.get("Total Number of Grants", "")),
                    path.name,
                )


def grant_program_labels():
    """(year, code, label) from the legend sheets of the 2018-2021 workbooks."""
    for path in raw_files(SPIDER, "community_grants", "*.xlsx"):
        workbook = open_workbook(path.read_bytes())
        for sheet in {"Info", "Information", "Legend"} & set(workbook.sheet_names):
            for row in sheet_rows(workbook, sheet)[1:]:
                yield int(first_match(r"20\d\d", path.name)), text(row[0]), text(row[1])


def load_community_grants(con):
    """Grants the City gave to community organizations, 2010 onward.

    One row per grant; before 2018, one per organization and program. The files
    since 2022 are CSVs, the earlier ones a workbook per year.
    """
    files = csv_files("community_grants", "*Allocations*.csv")
    programs = csv_files("community_grants", "*Programs*.csv")
    if not files or not programs:
        return
    find_text_repairs(con, files, ["Organization"])
    con.execute("CREATE OR REPLACE TEMP TABLE toronto_wards (number INTEGER, name VARCHAR)")
    con.executemany("INSERT INTO toronto_wards VALUES (?, ?)", list(enumerate(WARDS, start=1)))
    # - 40 rows are blank and some 2025 rows are repeated exactly.
    # - The 2025 file joins overlapping lists: arts council grants appear under both
    #   'Toronto Arts Council' and Economic Development ('TAC Operating - Dance'...),
    #   and CHS, LASO and YCISI appear under code and full name. The fuller
    #   Economic Development full-name lists are kept.
    # - In 2024 the City's $26.6M transfer to the arts council is listed beside the
    #   grants the council made from it; the transfer is dropped, as in other years.
    # - Only the year is published, so the dates are that calendar year.
    # - Program codes are spelled out with the publisher's latest label for them.
    # - Wards are numbers before 2022. From 2019 they mean today's 25 wards and get
    #   their names; earlier numbers are the old 44-ward map and stay 'Ward 20'.
    table_from_rows(
        con,
        "raw.toronto_older_grants",
        {
            "year": "INTEGER",
            "division": "VARCHAR",
            "program": "VARCHAR",
            "recipient": "VARCHAR",
            "ward": "VARCHAR",
            "amount": "DOUBLE",
            "grant_number": "VARCHAR",
            "source_file": "VARCHAR",
        },
        older_grant_rows(),
    )
    table_from_rows(
        con,
        "toronto_grant_labels",
        {"year": "INTEGER", "code": "VARCHAR", "label": "VARCHAR"},
        grant_program_labels(),
    )
    ward_key = "regexp_replace(lower({}), '[^a-z]', '', 'g')"
    replace_source(
        con,
        "core.grants",
        "toronto.community_grants",
        f"""
        WITH labels AS (
            SELECT lower(code) AS code, arg_max(label, (year, label)) AS label FROM (
                SELECT * FROM toronto_grant_labels
                UNION ALL
                SELECT CAST(date_from_filename AS INTEGER), "Field Name / Item / Column name",
                       trim("Description / Definition")
                FROM {read_csv(programs)}
            ) WHERE label IS NOT NULL GROUP BY ALL
        ), recent AS (
            SELECT DISTINCT * EXCLUDE (_id) FROM {read_csv(files)}
            WHERE Organization IS NOT NULL
              AND NOT (date_from_filename = '2025' AND Division = 'Toronto Arts Council')
              AND NOT (date_from_filename = '2025' AND "Funding Program" IN ('CHS', 'LASO', 'YCISI'))
              AND NOT (date_from_filename = '2024' AND Organization = 'Toronto Arts Council')
        ), combined AS (
            SELECT CAST(date_from_filename AS INTEGER) AS year, trim(Division) AS division,
                   trim("Funding Program") AS program,
                   regexp_replace({repaired("Organization")}, '\\s+', ' ', 'g') AS recipient,
                   coalesce(toronto_wards.name, trim(Ward)) AS district,
                   {number('"Total Funding Amount"')} AS amount, {FILE_NAME}
            FROM recent
            LEFT JOIN toronto_wards ON {ward_key.format("toronto_wards.name")} = {ward_key.format("Ward")}
            UNION ALL
            SELECT DISTINCT ON (older.*) older.year, older.division, older.program, older.recipient,
                   CASE WHEN older.ward = 'NA' THEN NULL
                        WHEN older.ward LIKE '%,%' THEN 'Wards ' || older.ward
                        WHEN older.year >= 2019 THEN coalesce(toronto_wards.name, 'Ward ' || older.ward)
                        ELSE 'Ward ' || older.ward END,
                   older.amount, older.source_file
            FROM raw.toronto_older_grants AS older
            LEFT JOIN toronto_wards ON CAST(toronto_wards.number AS VARCHAR) = older.ward
        )
        SELECT 'toronto' AS level, {division_name("division")} AS organization, coalesce(label, program) AS program,
               {stated_name("recipient")} AS recipient,
               district, make_date(year, 1, 1) AS agreement_date, make_date(year, 12, 31) AS end_date,
               amount AS value, source_file
        FROM combined LEFT JOIN labels ON labels.code = lower(program)
    """,
    )
    con.execute("DROP TABLE toronto_wards")
    con.execute("DROP TABLE toronto_grant_labels")


# Spelling variants of one organization in the budget files -> the usual spelling.
# Real renames (e.g. Emergency Medical Services -> Toronto Paramedic Services) are kept.
ORGANIZATION_SPELLINGS = {
    "City's Council": "City Council",
    "Toronto Buildings": "Toronto Building",
    "Toronto Building Services": "Toronto Building",
    "Toronto Fire Services": "Fire Services",
    "Toronto Library Board": "Toronto Public Library",
    "Toronto Police Service Board": "Toronto Police Services Board",
    "Yonge Dundas Square": "Yonge-Dundas Square",
    "The Mayor's Office": "Mayor's Office",
    "Office of the Mayor": "Mayor's Office",
    "The Integrity Commissioner's Office": "Office of the Integrity Commissioner",
    "Integrity Commissioner's Office": "Office of the Integrity Commissioner",
    "Accountability Offices - Integrity Commissioner": "Office of the Integrity Commissioner",
    "The Lobbyist Registrar's Office": "Office of the Lobbyist Registrar",
    "Lobbyist Registrar": "Office of the Lobbyist Registrar",
    "Accountability Offices - Lobbyist Registrar": "Office of the Lobbyist Registrar",
    "The Ombudsman's Office": "Office of the Ombudsman",
    "Accountability Offices - Ombudsman": "Office of the Ombudsman",
    "Accountability Offices - Auditor General": "Auditor General's Office",
    "Office of the Chief financial Officer": "Office of the Chief Financial Officer",
    "Parking Tag Enforcement & Operations": "Parking Tags Enforcement & Operations",
    "Policy, Planning, Finance & Admin": "Policy, Planning, Finance & Administration",
    "Shelter, Support & Housing Admin": "Shelter, Support & Housing Administration",
    "Social Development, Finance & Admin": "Social Development, Finance & Administration",
    "Long Term Care Homes & Services": "Long-Term Care Homes & Services",
    "Long Term Care Homes Services": "Long-Term Care Homes & Services",
    "Facilities & Real Estate": "Facilities Management & Real Estate",
    "Toronto Region Conservation Authority": "Toronto & Region Conservation Authority",
    "Toronto & Region Conservation Authority (TRCA)": "Toronto & Region Conservation Authority",
    "Toronto Transit Commission-Conventional": "Toronto Transit Commission - Conventional",
    "Water Program": "Toronto Water",  # how the capital plans split Toronto Water
    "Wastewater Program": "Toronto Water",
    "Solid Waste Management": "Solid Waste Management Services",
    "Office of the CFO & Treasurer": "Office of the Chief Financial Officer & Treasurer",
    "Office of the Chief Financial Officer andTreasurer": "Office of the Chief Financial Officer & Treasurer",
    "Chief Information Security Office": "Office of the Chief Information Security Officer",
    "Environment & Climate Division": "Environment & Climate",
    "IDS Transit Expansion": "Transit Expansion",
    "Transit Expansion Office": "Transit Expansion",
    "Theatres - Sony Centre for the Performing Arts": "Sony Centre for the Performing Arts",
    "Theatres - St. Lawrence Centre for the Arts": "St. Lawrence Centre for the Arts",
    "St. Lawrence Cenmtre for the Arts": "St. Lawrence Centre for the Arts",
    "Theatres - Toronto Centre for the Arts": "Toronto Centre for the Arts",
    "CAPITAL & CORPORATE FINANCE / NON-PROGRAM": "Non-Program",
    "Capital & Corporate Finance / Non-Program": "Non-Program",
}

# Budget category labels used in 2011-2013 -> the label used since.
CATEGORY_SPELLINGS = {
    "services & rents": "Service & Rent",
    "contributions to capital": "Contribution To Capital",
    "interdivisional charges": "Inter-Divisional Charges",
    "interdivisional recoveries": "Inter-Divisional Recoveries",
    "transfers from capital fund": "Transfers From Capital",
    "sundry revenues": "Sundry & Other Revenues",
    "other revenues": "Other Revenue",
    "cost of sales": "Cost Of Goods Sold",
}


def organization_name(name):
    """An organization's usual spelling; the files mix '&' and 'and' freely."""
    name = text(name).replace(" and ", " & ")
    return ORGANIZATION_SPELLINGS.get(name, name)


def category_name(name):
    """One label per budget category, whatever its capitals and '&' or 'and'."""
    name = text(name).replace(" and ", " & ").replace(" And ", " & ")
    name = name.removeprefix("x")  # 'xTransfers From Capital' in the 2025 file
    # The 2010-2012 tables word the two reserve lines in a dozen ways.
    match = re.match(r"contributions? (from|to) reserve", name.lower())
    if match:
        return f"Contribution {match[1].title()} Reserves/Reserve Funds"
    return CATEGORY_SPELLINGS.get(name.lower(), re.sub(r"(?<![^ ])[a-z]", lambda m: m[0].upper(), name))


def appendix_budget_tables(zip_path):
    """The 'Program Summary by Expenditure Category' table of each workbook in a ZIP.

    The 2011 and 2012 budgets are one workbook per program. Each table has a
    column per year and kind (Actual, Budget), amounts in thousands, and total
    rows. Yields (file name, organization, header by column, rows).
    """
    with zipfile.ZipFile(zip_path) as bundle:
        for name in sorted(bundle.namelist()):
            if ".xls" not in name:
                continue
            workbook = open_workbook(bundle.read(name))
            for sheet in workbook.sheets_metadata:
                # Hidden sheets are leftovers from other programs' workbooks.
                if sheet.visible != SheetVisibleEnum.Visible:
                    continue
                rows = sheet_rows(workbook, sheet.name)
                labels = [
                    " ".join(text(c) for c in row if isinstance(c, str)).strip().upper() for row in rows
                ]
                first = next((i for i, label in enumerate(labels) if label.startswith("SALARIES")), None)
                last = next((i for i, label in enumerate(labels) if label.startswith("TOTAL NET EXP")), None)
                if first is None or last is None:
                    continue
                organization = next(text(c) for row in rows for c in row if isinstance(c, str) and text(c))
                if organization == "Table 4":  # a copy of City Planning's table in the Ombudsman's file
                    continue
                header = [
                    " ".join(filter(None, (text(row[column]) for row in rows[:first])))
                    for column in range(len(rows[0]))
                ]
                yield name.rsplit("/", 1)[-1], organization, header, rows[first:last]


def appendix_budget_rows(zip_path, wanted):
    """Budget rows from one ZIP. ``wanted`` lists the (year, kind) columns to take."""
    for file_name, organization, header, body in appendix_budget_tables(zip_path):
        columns = {}
        for column, label in enumerate(header):
            match = re.fullmatch(r"(20\d\d) (Actual|Approved|Budget|Approved Budget)s?( \$)?", label)
            if match:
                kind = "actual" if match[2] == "Actual" else "budget"
                # Where a label is repeated the second is right (Parking Authority, 2012 file).
                columns[int(match[1]), kind] = column
        is_revenue = False
        for row in body:
            label = next((text(c) for c in row if isinstance(c, str) and text(c)), "")
            if label.upper().startswith("TOTAL"):
                is_revenue = True  # revenues follow the total of expenditures
                continue
            for year, kind in wanted:
                amount = row[columns[year, kind]] if (year, kind) in columns else ""
                if not label or not is_number(amount):
                    continue
                # Revenue is loaded for budgets only: core has one 'revenue' measure.
                if is_revenue and kind == "actual":
                    continue
                yield (
                    year,
                    "revenue" if is_revenue else kind,
                    organization,
                    None,
                    re.sub(r" \(Le.*", "", label),
                    amount * 1000,
                    f"{zip_path.name}/{file_name}",
                )


def yearly_budget_rows(path, year):
    """Budget rows from a one-sheet-per-year workbook (2013 onward), in dollars."""
    workbook = open_workbook(path.read_bytes())
    for sheet in workbook.sheet_names:
        rows = sheet_rows(workbook, sheet)
        header = [text(cell) for cell in rows[0]] if rows else []
        if {"Program", "Category Name", str(year)} <= set(header):
            break
    else:
        raise ValueError(f"{path.name}: no sheet with a {year} budget column")
    kind_column = next(i for i, name in enumerate(header) if name.lower() in ("expense/revenue", "ex/rev"))
    amount_column = header.index(str(year))
    for row in rows[1:]:
        cells = dict(zip(header, row, strict=False))
        if not is_number(row[amount_column]) or not text(cells["Program"]) or cells["Program"] == 0:
            continue
        is_expense = row[kind_column].startswith("Exp")
        # Revenue is published as negative, except in the 2013-2014 file.
        sign = 1 if is_expense or "2013-2014" in path.name else -1
        service = text(cells.get("Service", ""))
        yield (
            year,
            "budget" if is_expense else "revenue",
            cells["Program"],
            None if service == "Not assigned" else service,
            cells["Category Name"],
            sign * row[amount_column],
            path.name,
        )


def operating_budget_rows():
    """All approved budgets, plus the 2008-2010 actuals printed beside them."""
    folder = {path.name: path for path in raw_files(SPIDER, "operating_budget")}
    # The 2012 files restate 2010 as final actuals; in 2011 some were projections.
    yield from appendix_budget_rows(
        folder["approved-operating-budget-summary-2011.zip"],
        [(2008, "actual"), (2009, "actual"), (2010, "budget"), (2011, "budget")],
    )
    yield from appendix_budget_rows(
        folder["approved-operating-budget-summary-2012.zip"], [(2010, "actual"), (2012, "budget")]
    )
    # No approved 2013 file exists; the 2013 column of the 2013-2014 file is the
    # budget in force when the next one was drafted. Its 2014 column is only the
    # recommendation, like the 'preliminary' 2016 file, so neither is loaded.
    yield from yearly_budget_rows(folder["recommended-operating-budget-summary-2013-2014.xls"], 2013)
    for name, path in folder.items():
        match = re.match(r"approved-operating-budget-summary-(20\d\d)\.xlsx|(202[01])-.*open-data", name)
        if match:
            yield from yearly_budget_rows(path, int(match[1] or match[2]))


def load_operating_budget(con):
    """The City's approved operating budget by program, service and category, 2010 onward.

    Expenses load as measure 'budget' (gross) and revenues as 'revenue', both
    positive. Actual spending exists only for 2008-2010.
    """
    if not raw_files(SPIDER, "operating_budget"):
        print(f"note: no files in {SPIDER}/operating_budget, skipped")
        return
    # Published lines go down to single cost items; core keeps the category level.
    # Zero lines are dropped: they are empty categories, or (TTC 2008) not published.
    totals = Counter()
    for year, measure, organization, service, category, amount, source_file in operating_budget_rows():
        totals[
            year,
            measure,
            organization_name(organization),
            service or None,
            category_name(category),
            source_file,
        ] += amount
    table_from_rows(
        con,
        "toronto_operating_budget",
        {
            "year": "INTEGER",
            "measure": "VARCHAR",
            "organization": "VARCHAR",
            "program": "VARCHAR",
            "category": "VARCHAR",
            "source_file": "VARCHAR",
            "amount": "DOUBLE",
        },
        ((*key, amount) for key, amount in totals.items() if round(amount, 2)),
    )
    replace_source(
        con,
        "core.spending",
        "toronto.operating_budget",
        """
        SELECT 'toronto' AS level, CAST(year AS VARCHAR) AS fiscal_year,
               make_date(year, 1, 1) AS period_start, make_date(year, 12, 31) AS period_end,
               'year' AS grain, organization, program, category, measure, amount, source_file
        FROM toronto_operating_budget
    """,
    )
    con.execute("DROP TABLE toronto_operating_budget")


PROJECT_NUMBER = r"[A-Z]{3}\d+.*"

# Project-number prefixes missing from the 2012 file, which has no rate-funded
# programs, and one whose program was renamed that year.
PROJECT_PREFIXES = {
    "AMB": "Toronto Paramedic Services",
    "TPA": "Toronto Parking Authority",
    "WAT": "Toronto Water",
    "WAS": "Toronto Water",
    "SOL": "Solid Waste Management Services",
}


def split_ward(label):
    """('13', 'Toronto Centre') from any of the ways the files write a ward."""
    label = text(label)
    if "City Wide" in label:
        return "CW", "City Wide"
    match = re.fullmatch(r"(?:Ward )?(\d+) ?-? ?(.*)", label)
    if match:
        return str(int(match[1])), match[2]
    match = re.fullmatch(r"(.*)-(\d\d)", label)
    return (str(int(match[2])), match[1]) if match else (None, label)


def capital_plan_rows(path):
    """Projects in one ten-year plan: a dict per project line, amounts in dollars."""
    plan_year = int(path.name[:4])
    workbook = open_workbook(path.read_bytes())
    # The 2012 file has the same list twice; 'Sheet1' is the one with program names.
    rows = sheet_rows(workbook, "Sheet1" if plan_year == 2012 else workbook.sheet_names[0])

    def year_columns(row):
        return {int(text(c)): i for i, c in enumerate(row) if re.fullmatch(r"20[1-3]\d", text(c))}

    top = max(range(8), key=lambda i: len(year_columns(rows[i])))
    years = year_columns(rows[top])
    if plan_year not in years:  # 2011: the first year is one row higher
        years |= {y: i for y, i in year_columns(rows[top - 1]).items() if y == plan_year}
    header = [text(cell) for cell in rows[top]]
    if "Project Name" not in header:  # 2010: names are one row lower
        top += 1
        header = [text(low) or high for low, high in zip(rows[top], header, strict=False)]
    column = {
        re.sub(r"[^a-z0-9]", "", name.lower()): i for i, name in reversed(list(enumerate(header))) if name
    }
    project, subproject = column["projectname"], column["subprojectname"]
    program = column.get("programagencyname", column.get("program"))
    # From 2019 the ward number and name have a column each; before, one label.
    ward_name = column.get("wardname") if "ward" in column and "wardname" in column else column.get("ward")
    ward_number = column.get("wardnumber", column.get("ward")) if plan_year >= 2019 else None
    ward_label = next(
        column[k] for k in ("ward", "wardname", "wardprojectnumber", "wardprojectnum") if k in column
    )
    number_column = column.get("projectnum", ward_label)
    # The ten-year total is the last total column ('Total 10 Year', '2010 to 2019').
    total = max(i for i, name in enumerate(header) if re.search(r"total|20\d\d\D+20\d\d", name.lower()))

    ward, program_name = (None, None), None
    for row in rows[top + 1 :]:
        label = text(row[ward_label])
        starts_ward = label and "Total" not in label and not re.fullmatch(PROJECT_NUMBER, label)
        if starts_ward and plan_year < 2019:
            ward = split_ward(label)
        if program is not None and text(row[program]):
            program_name = text(row[program])
        # Ward headings and total rows have no project name.
        if not text(row[project]):
            continue
        if plan_year >= 2019:
            ward = (text(row[ward_number]).lstrip("0"), text(row[ward_name]))
        number = text(row[number_column])
        amounts = [row[years[y]] if y in years else "" for y in range(plan_year, plan_year + 10)]
        yield {
            "plan_year": plan_year,
            "organization": program_name if program is not None else None,
            "project_number": number if re.fullmatch(PROJECT_NUMBER, number) else None,
            "project": text(row[project]),
            "subproject": text(row[subproject]),
            "ward_number": ward[0],
            "ward_name": ward[1],
            "category": re.sub(r" C0\d$", "", text(row[column["category"]]))
            if "category" in column
            else None,
            **{f"year_{i}": a * 1000 if is_number(a) else None for i, a in enumerate(amounts, start=1)},
            "ten_year_total": row[total] * 1000 if is_number(row[total]) else None,
            "source_file": path.name,
        }


def fill_capital_programs(projects):
    """Name the responsible program where a plan does not.

    Only the 2012 and 2019+ plans publish it. For the rest it is taken from the
    project number's prefix (as used in 2012) or, failing that, from other plans
    that have a project of the same name.
    """

    def key(name):
        return re.sub(r"[^a-z0-9]", "", name.lower())

    by_prefix, by_name = defaultdict(Counter), defaultdict(Counter)
    for row in projects:
        if row["organization"]:
            row["organization"] = organization_name(row["organization"])
            row["organization_from"] = "published"
            by_name[key(row["project"])][row["organization"]] += 1
            if row["project_number"]:
                by_prefix[row["project_number"][:3]][row["organization"]] += 1
    prefixes = {prefix: names.most_common(1)[0][0] for prefix, names in by_prefix.items()} | PROJECT_PREFIXES
    for row in projects:
        if row["organization"]:
            continue
        prefix, names = (row["project_number"] or "")[:3], by_name.get(key(row["project"]))
        if prefix in prefixes:
            row["organization"], row["organization_from"] = prefixes[prefix], "project number"
        elif names:
            row["organization"], row["organization_from"] = names.most_common(1)[0][0], "project name"
        else:
            row["organization_from"] = None


def load_capital_budget(con):
    """Ten-year capital plans by project and ward, one plan per year from 2010.

    raw.toronto_capital_by_ward keeps every plan with all ten years. Core gets
    each plan's first year, the only one that is an approved budget.
    """
    files = [
        path
        for path in raw_files(SPIDER, "capital_budget_by_ward", "*.xls*")
        if "by-program" not in path.name
    ]  # a one-page summary of the 2018 plan
    if not files:
        print(f"note: no files in {SPIDER}/capital_budget_by_ward, skipped")
        return
    projects = [row for path in files for row in capital_plan_rows(path)]
    fill_capital_programs(projects)
    columns = {
        "plan_year": "INTEGER",
        "organization": "VARCHAR",
        "organization_from": "VARCHAR",
        "project_number": "VARCHAR",
        "project": "VARCHAR",
        "subproject": "VARCHAR",
        "ward_number": "VARCHAR",
        "ward_name": "VARCHAR",
        "category": "VARCHAR",
        **{f"year_{i}": "DOUBLE" for i in range(1, 11)},  # year_1 is plan_year itself
        "ten_year_total": "DOUBLE",
        "source_file": "VARCHAR",
    }
    table_from_rows(
        con, "raw.toronto_capital_by_ward", columns, ([row[name] for name in columns] for row in projects)
    )
    # The 2014 file holds about a sixth of a normal plan, so its total would
    # look like a collapse in spending; it stays in raw only.
    replace_source(
        con,
        "core.spending",
        "toronto.capital_budget",
        """
        SELECT 'toronto' AS level, CAST(plan_year AS VARCHAR) AS fiscal_year,
               make_date(plan_year, 1, 1) AS period_start, make_date(plan_year, 12, 31) AS period_end,
               'year' AS grain, organization, project AS program, 'capital' AS category,
               'budget' AS measure, sum(year_1) AS amount, source_file
        FROM raw.toronto_capital_by_ward
        WHERE plan_year <> 2014
        GROUP BY ALL HAVING sum(year_1) <> 0
    """,
    )


def consulting_rows():
    """One row per consultant contract per year from the consulting workbooks."""
    for path in raw_files(SPIDER, "consulting_services", "*.xlsx"):
        workbook = open_workbook(path.read_bytes())
        for sheet in workbook.sheet_names:
            for row in sheet_rows(workbook, sheet):
                # Titles, the heading and the total at the bottom have no year.
                if re.fullmatch(r"20\d\d", text(row[0])) and is_number(row[9]):
                    budget_type = "Capital" if text(row[1]).upper() == "CAPITAL" else "Operating"
                    yield (text(row[0]), budget_type, *map(text, row[2:9]), row[9], path.name)


def load_consulting(con):
    """Consultant spending, 2012 onward: what was paid on each contract that year.

    These are yearly payments, not contract values, so they go to core.payments.
    raw.toronto_consulting adds the description, contract number and date (the
    date is free text, e.g. 'As billed').
    """
    if not csv_files("consulting_services", "*.xlsx"):
        return
    table_from_rows(
        con,
        "raw.toronto_consulting",
        {
            "year": "INTEGER",
            "budget_type": "VARCHAR",
            "service_area": "VARCHAR",
            "expense_category": "VARCHAR",
            "division": "VARCHAR",
            "contract_date": "VARCHAR",
            "contract_number": "VARCHAR",
            "consultant": "VARCHAR",
            "description": "VARCHAR",
            "amount": "DOUBLE",
            "source_file": "VARCHAR",
        },
        consulting_rows(),
    )
    replace_source(
        con,
        "core.payments",
        "toronto.consulting",
        f"""
        SELECT 'toronto' AS level, CAST(year AS VARCHAR) AS fiscal_year,
               make_date(year, 1, 1) AS period_start, make_date(year, 12, 31) AS period_end,
               division AS organization, 'Consulting services' AS program,
               {stated_name("consultant")} AS payee,
               'vendor' AS payment_type, amount, source_file
        FROM raw.toronto_consulting
    """,
    )


def load_development_incentives(con):
    """Properties approved for the City's EDGE and IMIT property-tax incentives.

    raw only: the lists name the owner and property but give no amount, so they
    cannot be rows of core.grants. EDGE is Economic Development and Growth in
    Employment; IMIT, the program before it, is Imagination, Manufacturing,
    Innovation and Technology. first_year is NULL when published as TBD or NA.
    """
    selects = []
    for program, folder in (("EDGE", "economic_development_incentives"), ("IMIT", "imit_incentives")):
        files = csv_files(folder)
        if not files:
            return
        selects.append(f"""
            SELECT '{program}' AS program, trim("Approved {program} Property") AS property,
                   trim("Registered Property Owner") AS owner,
                   try_cast("First Year of Grant Period" AS INTEGER) AS first_year,
                   try_cast("Proposed Total Gross Floor Area (sq.ft.)" AS INTEGER) AS floor_area_sq_ft,
                   "Is the site considered a Brownfield?" = 'Yes' AS is_brownfield,
                   "{program} Eligible Use" AS eligible_use, {FILE_NAME}
            FROM {read_csv(files)}
        """)
    con.execute(
        f"CREATE OR REPLACE TABLE raw.toronto_development_incentives AS {' UNION ALL '.join(selects)} ORDER BY ALL"
    )


# The price ranges in the capital project list, in dollars.
PIPELINE_RANGES = {
    "Up to $5M": (0, 5_000_000),
    "$5M to $50M": (5_000_000, 50_000_000),
    "Over $50M": (50_000_000, None),
}


def load_capital_pipeline(con):
    """Capital projects the City plans to put out to tender.

    Kept in raw only: the list gives a price range instead of a cost, a year
    instead of dates, and no ward or address, so it does not fit
    core.infrastructure_projects.
    """
    files = csv_files("capital_project_pipeline")
    if not files:
        return
    ranges = ", ".join(
        f"('{label}', {low}, {high or 'NULL'})" for label, (low, high) in PIPELINE_RANGES.items()
    )
    con.execute(f"""
        CREATE OR REPLACE TABLE raw.toronto_capital_pipeline AS
        SELECT trim("Name and Construction Contract Number") AS title, "Type of Work" AS work_type,
               trim("Scope of Work: Detailed Description") AS description,
               {division_name('"Delivery Division"')} AS delivery_division,
               {division_name('"Project Owner (Division)"')} AS organization,
               try_cast("Target Sourcing Year" AS INTEGER) AS sourcing_year,
               try_cast("Target Award Year" AS INTEGER) AS award_year, "Sourcing Type" AS sourcing_type,
               "Estimated Range" AS estimated_range, r.low::DECIMAL(18, 2) AS estimate_low,
               r.high::DECIMAL(18, 2) AS estimate_high,
               try_cast("Estimated Contract Term (Months)" AS INTEGER) AS months, {FILE_NAME}
        FROM {read_csv(files)}
        LEFT JOIN (VALUES {ranges}) AS r(label, low, high) ON trim("Estimated Range") = r.label
    """)


def load_open_solicitations(con):
    """The City's list of calls for bids, the oldest from 2008. It gives no amounts, so raw only."""
    files = csv_files("open_solicitations")
    if not files:
        return
    con.execute(f"""
        CREATE OR REPLACE TABLE raw.toronto_open_solicitations AS
        SELECT "Document Number" AS document_number, "RFx (Solicitation) Type" AS solicitation_type,
               try_cast("Issue Date" AS DATE) AS issue_date,
               try_cast("Submission Deadline" AS DATE) AS deadline, "High Level Category" AS category,
               trim("Solicitation Document Description") AS description,
               {division_name("Division")} AS division, Wards AS wards, {FILE_NAME}
        FROM {read_csv(files)}
    """)


def load_police_statistics(con):
    """The Toronto Police yearly statistics on money, 2014 on, kept in raw only.

    raw.toronto_police_gross_budget holds the budget and its split in percent;
    raw.toronto_police_divisions the final spending of each police division. Both
    are parts of what police_budget and operating_budget already have in core.
    """
    budget_files = csv_files("police_operating_budget_by_feature")
    division_files = csv_files("police_expenditures_by_division")
    if budget_files:
        con.execute(f"""
            CREATE OR REPLACE TABLE raw.toronto_police_gross_budget AS
            SELECT CAST(YEAR AS INTEGER) AS year, CATEGORY AS category, SUBTYPE AS line,
                   {number("COUNT_")} AS value, {FILE_NAME}
            FROM {read_csv(budget_files)}
        """)
    if division_files:
        con.execute(f"""
            CREATE OR REPLACE TABLE raw.toronto_police_divisions AS
            SELECT CAST(YEAR AS INTEGER) AS year, DIVISION AS division, COMMAND AS command,
                   {number("GROSS_EXPENDITURE__FINAL_")}::DECIMAL(18, 2) AS amount, {FILE_NAME}
            FROM {read_csv(division_files)}
        """)


def load_section_37(con):
    """What developers agreed to give for extra height or density -> raw.toronto_section_37.

    One row per by-law or tribunal order, by ward. The value is the City's, for money and for things to be
    built or kept, and the text can list several. Kept in raw only: it is neither spending nor revenue of
    a year, since it may be paid or built long after, or never if the building is not.
    """
    files = csv_files("section_37")
    if not files:
        return
    wards = ", ".join(
        f"({number}, '{name.replace("'", "''")}')" for number, name in enumerate(WARDS, start=1)
    )
    con.execute(f"""
        CREATE OR REPLACE TABLE raw.toronto_section_37 AS
        SELECT CAST(_id AS INTEGER) AS row_id, try_cast(Ward AS INTEGER) AS ward_number, w.name AS ward,
               try_cast(left("Council/OMB Date", 10) AS DATE) AS decision_date,
               {number('"Monetary Value"')}::DECIMAL(18, 2) AS value, trim(ByLaw) AS by_law,
               trim("Location") AS location, trim("Community Benefits") AS benefits, {FILE_NAME}
        FROM {read_csv(files)}
        LEFT JOIN (VALUES {wards}) AS w(number, name) ON w.number = try_cast(Ward AS INTEGER)
        ORDER BY row_id
    """)


MONTHS = [calendar.month_name[number] for number in range(1, 13)]


def load_development_charges(con):
    """Development charges collected from developers, by month: core.spending, measure revenue.

    One workbook a year, 2017 to 2022. The amount is what was collected less what was refunded.
    The City holds the money in reserves until it builds something, and its yearly accounts count
    it as revenue only then, so this must not be added to their figures.
    """
    rows = []
    for path in csv_files("development_charge_revenues", "dc-revenues-*.xlsx"):
        workbook = open_workbook(path.read_bytes())
        for sheet in workbook.sheets_metadata:
            if sheet.visible != SheetVisibleEnum.Visible:
                continue  # one stray line of another report
            found, printed = [], None
            for year, month, gross, refunds, net in (row[:5] for row in sheet_rows(workbook, sheet.name)):
                if month in MONTHS:
                    found.append((int(year), MONTHS.index(month) + 1, gross, refunds or 0, net, path.name))
                elif not year and not month and isinstance(net, float):
                    printed = net
            if printed is None or abs(sum(row[4] for row in found) - printed) >= 1:
                raise ValueError(f"{path.name}: the months do not add up to the total on the sheet")
            rows += found
    if not rows:
        return
    money = dict.fromkeys(("gross", "refunds", "net"), "DECIMAL(18, 2)")
    columns = {"year": "INTEGER", "month": "INTEGER", **money, "source_file": "VARCHAR"}
    table_from_rows(con, "raw.toronto_development_charges", columns, rows)
    replace_source(
        con,
        "core.spending",
        "toronto.development_charges",
        """
        SELECT 'toronto' AS level, year::VARCHAR AS fiscal_year, make_date(year, month, 1) AS period_start,
            last_day(make_date(year, month, 1)) AS period_end, 'month' AS grain,
            'Development charges' AS category, 'revenue' AS measure, net AS amount, source_file
        FROM raw.toronto_development_charges
    """,
    )


def load_fir_return(con):
    """The City's own copy of its yearly return to the Province: schedules 10 and 40, 2024 on.

    Kept in raw only. The Province's file for every municipality (legislatures.fir_toronto) holds
    the same lines for more years and fills core.spending; this copy is there to check it.
    """
    rows = []
    for path in csv_files("fir_revenues_and_expenses", "*.xlsx"):
        year = int(first_match(r"20\d\d", path.name))
        workbook = open_workbook(path.read_bytes())
        for sheet, schedule in (("Revenue", "10"), ("Expenses", "40")):
            columns = None  # {place in the row: column number of the return}
            for row in sheet_rows(workbook, sheet):
                cells = [text(cell) for cell in row]
                codes = {
                    place: int(float(cell))
                    for place, cell in enumerate(cells)
                    if re.fullmatch(r"\d{1,2}(\.0)?", cell)
                }
                line = next((place for place, cell in enumerate(cells) if re.fullmatch(r"\d{4}", cell)), None)
                if columns is None and codes and line is None:
                    columns = codes
                elif columns and line is not None:
                    words = [cell for cell in cells[line + 1 : min(columns)] if cell]
                    rows += [
                        (year, schedule, cells[line], " - ".join(words), column, row[place], path.name)
                        for place, column in columns.items()
                        if isinstance(row[place], (int, float))
                    ]
    if not rows:
        return
    columns = {
        "year": "INTEGER",
        "schedule": "VARCHAR",
        "line": "VARCHAR",
        "label": "VARCHAR",
        "column_number": "INTEGER",
        "amount": "DECIMAL(18, 2)",
        "source_file": "VARCHAR",
    }
    table_from_rows(con, "raw.toronto_fir_return", columns, rows)


LOADERS = {
    "council_votes": load_council_votes,
    "office_expenses": load_office_expenses,
    "council_travel": load_council_travel,
    "pcards": load_pcards,
    "awarded_contracts": load_awarded_contracts,
    "non_competitive_contracts": load_non_competitive_contracts,
    "operating_budget": load_operating_budget,
    "capital_budget": load_capital_budget,
    "consulting": load_consulting,
    "police_budget": load_police_budget,
    "community_grants": load_community_grants,
    "development_incentives": load_development_incentives,
    "capital_pipeline": load_capital_pipeline,
    "open_solicitations": load_open_solicitations,
    "police_statistics": load_police_statistics,
    "development_charges": load_development_charges,
    "fir_return": load_fir_return,
    "section_37": load_section_37,
}
