"""The City of Toronto's finances beyond spending, and every Ontario municipality's yearly return.

From the Financial Information Return, which each municipality files with the Province: property tax
by class, reserves, debt, the City's own companies, and staff. ingest.legislatures loads Toronto's
revenue and expenses from the same files into core.spending; nothing here repeats them.
"""

import csv
import re
import tempfile
import zipfile
from pathlib import Path

from ingest.common import first_match, raw_files, replace_source, sql_path
from ingest.legislatures import _save_raw

PORTAL = "toronto_open_data"

# The schedules kept for every municipality: statistics (households, population), revenue, grants and
# fees, tax by class, expenses, reserves, balance sheet, debt, companies, staff.
SCHEDULES = ("02X", "10X", "12X", "26A", "40X", "60X", "70X", "74A", "74C", "76X", "80A")
TORONTO = "1999"  # its assessment code
# Until 2008 the return counted debt repayment and money put into reserves as spending.
FROM_YEAR = 2009


def load_municipal_returns(con):
    """Every Ontario municipality's return since 2009: raw.fir_municipalities, one row per filled cell.

    Kept in raw only: 444 municipalities in 2009, but 372 so far for 2025, because many file late, so a
    provincial total or a ranking needs a year that nearly all have filed. An upper tier (a region or
    county) and the towns in it each report their own money. The words of each line are in
    raw.fir_lines, by year, because they change.
    """
    archives = [
        path
        for path in raw_files("page_links", "ontario_fir", "fir_data_*.zip")
        if int(first_match(r"\d{4}", path.name)) >= FROM_YEAR
    ]
    if not archives:
        print("note    city_finances.municipal_returns: no yearly files, skipped")
        return
    con.execute("""
        CREATE OR REPLACE TABLE raw.fir_municipalities (year SMALLINT, municipality_code VARCHAR, schedule VARCHAR,
            line VARCHAR, col VARCHAR, amount DOUBLE, value_text VARCHAR);
        CREATE OR REPLACE TABLE raw.fir_municipality_names (year SMALLINT, municipality_code VARCHAR, municipality VARCHAR,
            tier VARCHAR, source_file VARCHAR);
        CREATE OR REPLACE TABLE raw.fir_lines (year SMALLINT, schedule VARCHAR, line VARCHAR, col VARCHAR,
            schedule_label VARCHAR, line_label VARCHAR, column_label VARCHAR)
    """)
    for path in archives:
        with tempfile.TemporaryDirectory() as folder, zipfile.ZipFile(path) as archive:
            data = Path(archive.extract(archive.namelist()[0], folder))
            con.execute(f"""
                CREATE OR REPLACE TEMP TABLE fir AS
                SELECT MARSYEAR::SMALLINT AS year, ASSESSMENT_CODE AS municipality_code, trim(MUNICIPALITY_DESC) AS municipality,
                    TIER_CODE AS tier, regexp_extract(SLC, '^slc\\.(\\w+)\\.', 1) AS schedule,
                    regexp_extract(SLC, '\\.L(\\w+)\\.', 1) AS line, regexp_extract(SLC, '\\.(\\w+)$', 1) AS col,
                    trim(SCHEDULE_DESC) AS schedule_label, trim(SCHEDULE_LINE_DESC) AS line_label,
                    trim(SCHEDULE_COLUMN_DESC) AS column_label, TRY_CAST(AMOUNT AS DOUBLE) AS amount,
                    nullif(trim(VALUE_TEXT), '') AS value_text
                FROM read_csv({sql_path(data)}, header = true, all_varchar = true, quote = '"', strict_mode = false,
                    ignore_errors = true)
            """)
            # Text is kept only where it names something; schedule 02 also names people.
            con.execute(f"""
                INSERT INTO raw.fir_municipalities
                SELECT year, municipality_code, schedule, line, col, amount, CASE WHEN schedule <> '02X' THEN value_text END
                FROM fir WHERE schedule IN {SCHEDULES} AND (amount IS NOT NULL OR value_text IS NOT NULL AND schedule <> '02X')
                ORDER BY ALL;
                INSERT INTO raw.fir_municipality_names
                SELECT DISTINCT year, municipality_code, municipality, tier, '{path.name}' FROM fir ORDER BY ALL;
                INSERT INTO raw.fir_lines
                SELECT year, schedule, line, col, max(schedule_label), max(line_label), max(column_label)
                FROM fir WHERE schedule IN {SCHEDULES} GROUP BY year, schedule, line, col ORDER BY ALL
            """)
    con.execute("DROP TABLE fir")
    _load_toronto(con)


# Schedule 74A lists the net debt by what it was borrowed for on lines 1405 to 1490.
CITY_LINES = """
    SELECT m.*, l.line_label AS label, l.column_label FROM raw.fir_municipalities m
    LEFT JOIN raw.fir_lines l USING (year, schedule, line, col) WHERE municipality_code = '{code}'
"""


def _load_toronto(con):
    """Toronto's property tax, reserves, debt, companies and staff from its return: core tables."""
    con.execute(f"CREATE OR REPLACE TEMP VIEW city AS {CITY_LINES.format(code=TORONTO)}")
    period = """'toronto' AS level, year::VARCHAR AS fiscal_year, make_date(year, 1, 1) AS period_start,
        make_date(year, 12, 31) AS period_end, 'year' AS grain, 'fir_data_' || year || '.zip' AS source_file"""

    # Classes that a change of rules split ("new construction") are put with their class.
    replace_source(
        con,
        "core.finances",
        "city_finances.property_tax",
        f"""
        SELECT {period}, 'Property tax by class' AS statement,
            CASE WHEN line IN ('9170', '9190', '9192') THEN 'Added during the year and other'
                 WHEN line = '9160' THEN 'Shared properties' WHEN line = '9199' THEN 'Total'
                 ELSE trim(regexp_replace(label, ' new construction.*$', '')) END AS item,
            CASE col WHEN '04' THEN 'City' ELSE 'School boards' END AS detail, 'flow' AS kind, 'actual' AS measure,
            line = '9199' AS is_total, sum(amount) AS amount, 'city_accounts' AS basis
        FROM city WHERE schedule = '26A' AND col IN ('04', '06') AND amount <> 0
            AND (line < '1000' OR line IN ('9160', '9170', '9190', '9192', '9199'))
        GROUP BY ALL
    """,
    )
    replace_source(
        con,
        "core.finances",
        "city_finances.reserves",
        f"""
        SELECT {period}, 'Reserves and reserve funds' AS statement, label AS item,
            CASE col WHEN '01' THEN 'Set aside by law or agreement' WHEN '02' THEN 'Reserve funds' ELSE 'Reserves' END AS detail,
            'balance' AS kind, 'actual' AS measure, line = '2099' AS is_total, sum(amount) AS amount, 'city_balances' AS basis
        FROM city WHERE schedule = '60X' AND col IN ('01', '02', '03') AND amount <> 0
            -- 58xx and 60xx are more detail on some of the lines above them
            AND (line = '2099' OR line BETWEEN '5010' AND '5699')
        GROUP BY ALL
    """,
    )
    replace_source(
        con,
        "core.finances",
        "city_finances.debt",
        f"""
        SELECT {period}, 'Net long-term debt' AS statement, CASE line WHEN '9910' THEN 'Total' ELSE label END AS item,
            'balance' AS kind, 'actual' AS measure, line = '9910' AS is_total, amount, 'city_balances' AS basis
        FROM city WHERE schedule = '74A' AND amount <> 0 AND (line BETWEEN '1405' AND '1490' OR line = '9910')
        UNION ALL BY NAME
        SELECT {period}, 'Payments on long-term debt' AS statement, column_label AS item, 'flow' AS kind, 'actual' AS measure,
            false AS is_total, amount, 'city_balances' AS basis
        FROM city WHERE schedule = '74C' AND line = '3099' AND col IN ('01', '02') AND amount <> 0
    """,
    )
    # A column for each company; its name is the text in line 000A.
    replace_source(
        con,
        "core.finances",
        "city_finances.companies",
        f"""
        WITH names AS (SELECT year, col, CASE WHEN value_text ILIKE 'Enwave%' THEN 'Enwave Energy Corporation'
                           ELSE regexp_replace(value_text, '\\s+', ' ', 'g') END AS organization
                       FROM city WHERE schedule = '76X' AND line = '000A' AND value_text IS NOT NULL)
        SELECT {period}, organization, 'City companies' AS statement,
            CASE line WHEN '0299' THEN 'Total assets' WHEN '0499' THEN 'Total liabilities' WHEN '0810' THEN 'Revenues'
                WHEN '0820' THEN 'Expenses' WHEN '1010' THEN 'City''s share of net income' ELSE 'Dividends paid to the City' END AS item,
            CASE WHEN line < '0500' THEN 'balance' ELSE 'flow' END AS kind, 'actual' AS measure, line = '1010' AS is_total, amount,
            'enterprise_results' AS basis
        FROM city JOIN names USING (year, col)
        WHERE schedule = '76X' AND line IN ('0299', '0499', '0810', '0820', '1010', '1020') AND amount <> 0
    """,
    )
    # Uniformed and civilian staff (0211, 0212, ...) are parts of the line above them.
    replace_source(
        con,
        "core.counts",
        "city_finances.staff",
        f"""
        SELECT {period}, CASE WHEN line > '0298' THEN 'Joint local boards' ELSE 'City and its agencies' END AS organization,
            label AS item, column_label AS detail, 'positions' AS unit,
            line IN ('0298', '0398') OR label IN ('Uniform', 'Civilian') AS is_total, amount AS value
        FROM city WHERE schedule = '80A' AND line BETWEEN '0205' AND '0398' AND line <> '0300' AND col IN ('01', '02', '03')
            AND amount <> 0
    """,
    )


# --- Open data ------------------------------------------------------------------------


def load_attendance(con):
    """Who was at meetings of City Council and its committees, 2006 on: core.attendance.

    One row per member and session (morning, afternoon or evening) for the bodies the member sits on.
    Being marked absent has many ordinary reasons, such as illness or another meeting at the same time.
    """
    rows = []
    for path in raw_files(PORTAL, "council_attendance", "*.csv"):
        with path.open(encoding="utf-8-sig", newline="") as handle:
            for record in csv.DictReader(handle):
                # The newest file writes "First Name" for "FirstName", and so on.
                row = {
                    re.sub(r"[^a-z]", "", name.lower()): (value or "").strip()
                    for name, value in record.items()
                    if name
                }
                rows.append(
                    {
                        "term": row["term"],
                        "person_name": " ".join(f"{row['firstname']} {row['lastname']}".split()),
                        "body": row["committee"],
                        "meeting": row.get("mtgnum") or row.get("mtg"),
                        "session_date": row["sessiondate"][:10],
                        "session_type": row["sessiontype"],
                        "present": {"Y": True, "N": False}.get(row["present"].upper()),
                        "source_file": path.name,
                    }
                )
    if not rows:
        print("note    city_finances.attendance: no files, skipped")
        return
    _save_raw(con, "toronto_council_attendance", rows)
    replace_source(
        con,
        "core.attendance",
        "city_finances.attendance",
        "SELECT DISTINCT 'toronto' AS level, * REPLACE (try_cast(session_date AS DATE) AS session_date) FROM raw.toronto_council_attendance",
    )


def load_police_personnel(con):
    """Toronto police staff by command (2014 on) and by rank: core.counts, in people.

    In the table by rank, the column RANK says uniform or civilian, and CLASSIFICATION is the rank.
    """
    for source, folder, item, detail in (
        ("police_by_command", "police_personnel_by_command", "COMMAND", "NULL"),
        ("police_by_rank", "police_personnel_by_rank", "RANK", "CLASSIFICATION"),
    ):
        files = raw_files(PORTAL, folder, "*.csv")
        if not files:
            continue
        replace_source(
            con,
            "core.counts",
            f"city_finances.{source}",
            f"""
            SELECT 'toronto' AS level, YEAR AS fiscal_year, make_date(YEAR::INTEGER, 1, 1) AS period_start,
                make_date(YEAR::INTEGER, 12, 31) AS period_end, 'year' AS grain, 'Toronto Police Service' AS organization,
                -- "Chief'S Command"
                replace({item}, '''S', '''s') AS item, {detail} AS detail, 'people' AS unit, false AS is_total,
                sum(try_cast(replace(COUNT_, ',', '') AS DOUBLE)) AS value, '{files[0].name}' AS source_file
            FROM read_csv({sql_path(files[0])}, header = true, all_varchar = true, strict_mode = false) GROUP BY ALL
        """,
        )


LOADERS = {
    "municipal_returns": load_municipal_returns,
    "attendance": load_attendance,
    "police_personnel": load_police_personnel,
}
