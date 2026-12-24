"""Statistics Canada reference tables: prices, population, spending by function.

Each folder under data/raw/statcan/ holds one full-table zip (``<id>-eng.zip``)
with a long data CSV and a metadata CSV. Published values are scaled by
SCALAR_FACTOR (units or millions) and are converted to plain dollars here.
"""

import tempfile
import zipfile
from contextlib import contextmanager
from pathlib import Path

from ingest.common import raw_files, replace_source, sql_path

# Top-level government functions (CCOFOG) -> dashboard sector. sectors.py reads
# this too, so the function data and the organization map share one vocabulary.
FUNCTION_SECTORS = {
    "701": "General government",
    "702": "Defence",
    "703": "Public safety and justice",
    "704": "Economy and jobs",
    "705": "Environment",
    "706": "Social services and housing",
    "707": "Health",
    "708": "Culture and recreation",
    "709": "Education",
    "710": "Social services and housing",
}
# Sub-functions that have a sector of their own, apart from their parent's.
SUBFUNCTION_SECTORS = {
    "7017": "Debt charges",
    "7045": "Transportation and infrastructure",
}

FUNCTION_COLUMN = '"Canadian Classification of Functions of Government (CCOFOG)"'
STATEMENT_COLUMN = '"Statement of operations and balance sheet"'
DOLLARS = "TRY_CAST(VALUE AS DOUBLE) * power(10, CAST(SCALAR_ID AS INTEGER))"


@contextmanager
def statcan_table(con, name):
    """Expose one StatCan zip as the temp view ``statcan``; yields the zip's name.

    Yields None (after printing a note) when the zip has not been downloaded.
    DuckDB cannot read inside a zip, so the CSV is unpacked to a temp folder.
    """
    zips = raw_files("statcan", name, "*-eng.zip")
    if not zips:
        print(f"note: no StatCan zip in data/raw/statcan/{name}, nothing loaded")
        yield None
        return
    with tempfile.TemporaryDirectory() as folder, zipfile.ZipFile(zips[-1]) as archive:
        data_csv = next(n for n in archive.namelist() if not n.endswith("_MetaData.csv"))
        path = Path(archive.extract(data_csv, folder))
        con.execute(
            "CREATE OR REPLACE TEMP VIEW statcan AS "
            f"SELECT * FROM read_csv({sql_path(path)}, header = true, all_varchar = true)"
        )
        try:
            yield zips[-1].name
        finally:
            con.execute("DROP VIEW statcan")


def load_cpi(con):
    """Table 18-10-0004: all-items consumer price index (2002=100), monthly.

    One row per month and place. "Toronto" is the Toronto metropolitan area,
    the smallest area StatCan prices. Not seasonally adjusted.
    """
    with statcan_table(con, "cpi_monthly") as file:
        if file is None:
            return
        # "All-items (1992=100)" is the same index on an older base: excluded.
        replace_source(
            con,
            "core.reference_series",
            "reference.cpi",
            f"""
            SELECT 'cpi' AS series,
                   CASE GEO WHEN 'Toronto, Ontario' THEN 'Toronto' ELSE GEO END AS geography,
                   CAST(REF_DATE || '-01' AS DATE) AS period_date,
                   CAST(VALUE AS DOUBLE) AS value,
                   '{file}' AS source_file
            FROM statcan
            WHERE GEO IN ('Canada', 'Ontario', 'Toronto, Ontario')
              AND "Products and product groups" = 'All-items'
              AND UOM = '2002=100'
              AND VALUE IS NOT NULL
        """,
        )


def load_population(con):
    """Table 17-10-0009: population estimates on the first day of each quarter.

    Canada and Ontario only; the table has no cities (see population_toronto).
    """
    with statcan_table(con, "population_quarterly") as file:
        if file is None:
            return
        replace_source(
            con,
            "core.reference_series",
            "reference.population",
            f"""
            SELECT 'population' AS series, GEO AS geography,
                   CAST(REF_DATE AS DATE) AS period_date,
                   CAST(VALUE AS DOUBLE) AS value,
                   '{file}' AS source_file
            FROM statcan
            WHERE GEO IN ('Canada', 'Ontario') AND VALUE IS NOT NULL
        """,
        )


def load_population_toronto(con):
    """Table 17-10-0155: City of Toronto population on July 1 of each year.

    Labelled 'Toronto (city)' because the price index for 'Toronto' covers the
    whole metropolitan area. The city is the right base for city spending.
    """
    with statcan_table(con, "population_municipal") as file:
        if file is None:
            return
        replace_source(
            con,
            "core.reference_series",
            "reference.population_toronto",
            f"""
            SELECT 'population' AS series, 'Toronto (city)' AS geography,
                   make_date(CAST(REF_DATE AS INTEGER), 7, 1) AS period_date,
                   CAST(VALUE AS DOUBLE) AS value,
                   '{file}' AS source_file
            FROM statcan
            WHERE GEO = 'Toronto (C), Ontario' AND VALUE IS NOT NULL
        """,
        )


def cofog_select(table_id, file):
    """SELECT giving one row per year, place, government component and function."""
    sectors = {**FUNCTION_SECTORS, **SUBFUNCTION_SECTORS}
    cases = " ".join(f"WHEN '{code}' THEN '{name}'" for code, name in sectors.items())
    parents = " ".join(f"WHEN '{code}' THEN '{name}'" for code, name in FUNCTION_SECTORS.items())
    # Names end in their code(s): "Health [707]", "Old age [7102]",
    # "Sickness and disability [7101, 7103]". Three digits = top level.
    return f"""
        SELECT '{table_id}' AS table_id,
               CAST(REF_DATE AS INTEGER) AS ref_year,
               GEO AS geography,
               "Public sector components" AS component,
               codes AS function_code,
               codes[1:3] AS top_level_code,
               length(codes) = 3 AS is_top_level,
               function_name,
               -- Some components publish only top-level functions. Rows with
               -- is_leaf are the most detailed ones available: they add up to
               -- the total exactly once.
               length(codes) > 3 OR count(*) OVER (
                   PARTITION BY REF_DATE, GEO, "Public sector components", codes[1:3]) = 1 AS is_leaf,
               coalesce(CASE codes {cases} END, CASE codes[1:3] {parents} END) AS sector,
               amount, status, '{file}' AS source_file
        FROM (SELECT *, trim({FUNCTION_COLUMN}) AS function_name,
                     regexp_extract({FUNCTION_COLUMN}, '\\[([0-9, ]+)\\]', 1) AS codes,
                     {DOLLARS} AS amount,
                     CASE SYMBOL WHEN 'p' THEN 'preliminary' WHEN 'r' THEN 'revised' END AS status
              FROM statcan)
    """


def load_cofog(con):
    """Tables 10-10-0005 and 10-10-0024: annual expense by government function.

    raw.cofog keeps both tables in full, one row per year, place, government
    component and function. ref_year is the fiscal year ending closest to
    December 31, so 2024 is April 2024 - March 2025 for Canada and Ontario and
    calendar 2024 for municipalities. Table 0024 is not consolidated: a
    provincial grant to a hospital counts in both, so never add components
    together. Table 0005 removes those internal transfers.
    """
    parts = []
    for name, table_id in (
        ("spending_by_function_consolidated", "10-10-0005"),
        ("spending_by_function_by_component", "10-10-0024"),
    ):
        with statcan_table(con, name) as file:
            if file is None:
                continue
            part = f"cofog_{table_id.replace('-', '_')}"
            con.execute(f"CREATE OR REPLACE TEMP TABLE {part} AS {cofog_select(table_id, file)}")
            parts.append(part)
    if not parts:
        return
    con.execute(
        "CREATE OR REPLACE TABLE raw.cofog AS "
        + " UNION ALL BY NAME ".join(f"SELECT * FROM {part}" for part in parts)
    )
    for part in parts:
        con.execute(f"DROP TABLE {part}")
    load_cofog_core(con)


def load_cofog_core(con):
    """Federal and Ontario governments' own spending by function -> core.spending.

    Comes from table 0024, because the consolidated table has no federal-only
    or province-only series. Transfers to other governments and to hospitals
    and school boards are included in the payer's figures.
    """
    interest = "SELECT NULL::INTEGER AS ref_year, NULL::DOUBLE AS amount, NULL AS source_file WHERE false"
    if con.execute("""SELECT count(*) FROM duckdb_tables() WHERE schema_name = 'raw'
                      AND table_name = 'statcan_provincial_finance'""").fetchone()[0]:
        interest = """SELECT ref_year, amount, source_file FROM raw.statcan_provincial_finance
                      WHERE line = 'Interest expense [24]' AND kind = 'flow'"""
    # Only top-level functions, so nothing is counted twice, with one exact
    # split: debt charges are taken out of "General public services". The
    # province's own 7017 is not published, but StatCan puts all interest in
    # that function, so Ontario uses interest expense from table 10-10-0017.
    # (Where both exist, for Ontario municipalities, they match 2016-2024.)
    # Transport (7045) stays inside "Economic affairs": it is published for the
    # federal government but not for Ontario, so splitting it would mislead.
    replace_source(
        con,
        "core.spending",
        "reference.cofog_component",
        f"""
        WITH own AS (
            SELECT *, CASE component WHEN 'Federal government' THEN 'federal' ELSE 'ontario' END AS level
            FROM raw.cofog
            WHERE table_id = '10-10-0024' AND amount IS NOT NULL
              AND (component = 'Federal government'
                   OR (component = 'Provincial and territorial governments' AND geography = 'Ontario'))
        ), debt AS (
            SELECT 'federal' AS level, ref_year, amount, source_file FROM own
            WHERE level = 'federal' AND function_code = '7017'
            UNION ALL
            SELECT 'ontario', ref_year, amount, source_file FROM ({interest})
        ), lines AS (
            SELECT level, ref_year, own.source_file, sector,
                   CASE WHEN function_code = '701' AND debt.amount IS NOT NULL
                        THEN 'General public services excluding public debt [701]'
                        ELSE function_name END AS category,
                   own.amount - CASE WHEN function_code = '701' THEN coalesce(debt.amount, 0) ELSE 0 END AS amount
            FROM own LEFT JOIN debt USING (level, ref_year)
            WHERE is_top_level
            UNION ALL
            SELECT level, ref_year, debt.source_file, '{SUBFUNCTION_SECTORS["7017"]}',
                   'Public debt transactions [7017]', debt.amount
            FROM own JOIN debt USING (level, ref_year)
            WHERE function_code = '701'
        )
        SELECT level, CAST(ref_year AS VARCHAR) AS fiscal_year,
               make_date(ref_year, 4, 1) AS period_start,
               make_date(ref_year + 1, 3, 31) AS period_end,
               'year' AS grain, category, sector, 'actual' AS measure, amount, source_file
        FROM lines
    """,
    )


def load_finance_statement(con, folder, table):
    """One StatCan government finance table, Ontario rows only, as a raw table.

    One row per year, statement line and kind. ``kind`` is 'flow' for the
    year's amount (revenue, expense, or change in a balance) and 'balance' for
    what is held or owed at year end. Lines are nested (the bracketed code
    shows the level), so a sum over all lines means nothing.
    """
    with statcan_table(con, folder) as file:
        if file is None:
            return
        # The publisher repeats every revenue and expense line under "Stocks"
        # as well as "Transactions". Those copies are dropped: a line is a real
        # balance only if its two figures differ somewhere in the table.
        con.execute(f"""
            CREATE OR REPLACE TABLE raw.{table} AS
            WITH lines AS (
                SELECT CAST(REF_DATE AS INTEGER) AS ref_year,
                       GEO AS geography,
                       "Public sector components" AS component,
                       trim({STATEMENT_COLUMN}) AS line,
                       CASE "Display value" WHEN 'Stocks' THEN 'balance' ELSE 'flow' END AS kind,
                       {DOLLARS} AS amount,
                       CASE SYMBOL WHEN 'p' THEN 'preliminary' WHEN 'r' THEN 'revised' END AS status
                FROM statcan
                WHERE VALUE IS NOT NULL
            ), balance_lines AS (
                SELECT DISTINCT b.line
                FROM lines AS b LEFT JOIN lines AS f
                  ON f.kind = 'flow' AND (f.line, f.geography, f.ref_year) = (b.line, b.geography, b.ref_year)
                WHERE b.kind = 'balance' AND b.amount IS DISTINCT FROM f.amount
            )
            SELECT *, '{file}' AS source_file
            FROM lines
            WHERE geography = 'Ontario'
              AND (kind = 'flow' OR line IN (SELECT line FROM balance_lines))
        """)


def load_provincial_finance(con):
    """Table 10-10-0017: Ontario government revenue, expense and balance sheet."""
    load_finance_statement(con, "provincial_finance", "statcan_provincial_finance")


def load_municipal_finance(con):
    """Table 10-10-0020: the same for all Ontario local governments combined.

    This is every municipality in Ontario together, not Toronto.
    """
    load_finance_statement(con, "municipal_finance", "statcan_municipal_finance")


LOADERS = {
    "cpi": load_cpi,
    "population": load_population,
    "population_toronto": load_population_toronto,
    "provincial_finance": load_provincial_finance,  # before cofog, which uses its interest line
    "municipal_finance": load_municipal_finance,
    "cofog": load_cofog,
}
