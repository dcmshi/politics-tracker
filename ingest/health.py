"""Health money and health services: what no other loader's source gives.

Most public health money is already loaded with its government: the ministries' accounts and
payments (ontario), departments, programs and transfers (federal, public_accounts), the City's
budget and yearly return (toronto, legislatures). The money here repeats part of it as counted
by someone else, so it stays in schema raw and is never added to core.spending:

* raw.statcan_health_institutions: the books of Ontario's hospitals and other health
  institutions together. Most of their revenue is the province's own health spending.
* raw.statcan_residential_care: revenue and costs of nursing and residential care homes.
* raw.federal_major_transfers: the Canada Health Transfer and its neighbours by province, to
  next year's plan. For past years the Public Accounts give what was paid.

Population by age, ambulance response times and calls for an ambulance are not money. They go to
core.reference_series and core.counts.
"""

import re
from collections import Counter
from datetime import date

import duckdb
from parsel import Selector
from python_calamine import CalamineWorkbook

from ingest.common import full_match, raw_files, replace_source, sql_path, table_from_rows
from ingest.reference import DOLLARS, load_finance_statement, statcan_table

# "6 min 58 sec", with stray spaces in some years.
RESPONSE_TIME = r"\s*(\d+) min (\d+) sec\s*"


def load_institutions(con):
    """Table 10-10-0018: revenue, costs and balance sheet of Ontario's health institutions."""
    load_finance_statement(con, "health_institutions_finance", "statcan_health_institutions")


# Folder -> who runs the homes. The two tables use the same lines for revenue and costs.
CARE_OPERATORS = {"residential_care_public": "public", "residential_care_private": "private"}


def load_residential_care(con):
    """Tables 13-10-0101 and 13-10-0102: homes run by public bodies, and by everyone else.

    One row per year, place, kind of operator and line. Nursing homes are only part of it: homes
    for people with disabilities, mental illness or addictions count too. The profit margin is a
    percentage, so it is left out; it follows from revenue and expenses.
    """
    parts = []
    for folder, operator in CARE_OPERATORS.items():
        with statcan_table(con, folder) as file:
            if file is None:
                continue
            part = f"care_{operator}"
            con.execute(f"""
                CREATE OR REPLACE TEMP TABLE {part} AS
                SELECT CAST(REF_DATE AS INTEGER) AS ref_year, GEO AS geography, '{operator}' AS operator,
                       "Summary statistics" AS line, {DOLLARS} AS amount, '{file}' AS source_file
                FROM statcan
                WHERE GEO IN ('Canada', 'Ontario') AND UOM = 'Dollars' AND VALUE IS NOT NULL
            """)
            parts.append(part)
    if not parts:
        return
    con.execute(
        "CREATE OR REPLACE TABLE raw.statcan_residential_care AS "
        + " UNION ALL BY NAME ".join(f"SELECT * FROM {part}" for part in parts)
        + " ORDER BY ALL"
    )
    for part in parts:
        con.execute(f"DROP TABLE {part}")


# Age groups health spending depends on, as published -> series.
AGE_SERIES = {"65 years and older": "population_65_plus"}
OLDEST = ("80 to 84 years", "85 to 89 years", "90 years and older")


def load_population_by_age(con):
    """Table 17-10-0005: people aged 65 and over, and 80 and over, on July 1.

    80 and over is the sum of the three oldest groups; a year without one of them is left out.
    """
    with statcan_table(con, "population_by_age") as file:
        if file is None:
            return
        single = " ".join(f"WHEN '{group}' THEN '{series}'" for group, series in AGE_SERIES.items())
        oldest = ", ".join(f"'{group}'" for group in OLDEST)
        replace_source(
            con,
            "core.reference_series",
            "health.population_by_age",
            f"""
            WITH ages AS (
                SELECT GEO AS geography, make_date(CAST(REF_DATE AS INTEGER), 7, 1) AS period_date,
                       "Age group" AS age, CAST(VALUE AS DOUBLE) AS value
                FROM statcan
                WHERE GEO IN ('Canada', 'Ontario') AND Gender = 'Total - gender'
                  AND UOM = 'Persons' AND VALUE IS NOT NULL
            )
            SELECT CASE age {single} END AS series, geography, period_date, value, '{file}' AS source_file
            FROM ages WHERE age IN ({", ".join(f"'{group}'" for group in AGE_SERIES)})
            UNION ALL
            SELECT 'population_80_plus', geography, period_date, sum(value), '{file}'
            FROM ages WHERE age IN ({oldest})
            GROUP BY geography, period_date HAVING count(*) = {len(OLDEST)}
        """,
        )


def seconds(text):
    """'6 min 58 sec' as seconds. None where the file says there is no figure yet, or none at all."""
    match = re.fullmatch(RESPONSE_TIME, text or "")
    return int(match[1]) * 60 + int(match[2]) if match else None


def whole(text):
    """'8' as a number. None for words."""
    return int(text) if text and text.strip().isdigit() else None


def fraction(text):
    """'83.30%' and '0.75' as a fraction: the files use both. None if it is not a number."""
    match = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*(%?)\s*", text or "")
    if not match:
        return None
    value = float(match[1]) / (100 if match[2] else 1)
    # "80" without its sign would be 8,000%.
    return round(value, 4) if value <= 1 else None


def _csv(path):
    """A file's rows as dicts, with every heading on one line and trimmed."""
    with duckdb.connect() as reader:
        cursor = reader.execute(
            f"SELECT * FROM read_csv({sql_path(path)}, header = true, all_varchar = true)"
        )
        names = [" ".join(column[0].split()) for column in cursor.description]
        return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]


def load_ambulance_response(con):
    """How often ambulances arrived in time, by service area and seriousness of the call.

    raw.ontario_ambulance_response: the area's own target and the share of calls that met it.
    raw.ontario_ambulance_average: the average time. Toronto's also goes to
    core.reference_series. The City's own file of the shares, load_toronto_ambulances(), goes on to later
    years. Areas set their own targets, so one area's share says nothing about another's.
    """
    targets = raw_files("ontario_open_data", "ambulance_response_times", "paramedic_services_response_*.csv")
    averages = raw_files("ontario_open_data", "ambulance_response_times", "population_estimates_*.csv")
    if not targets or not averages:
        print("note: no ambulance response files, nothing loaded")
        return
    table_from_rows(
        con,
        "raw.ontario_ambulance_response",
        {
            "area": "VARCHAR",
            "year": "INTEGER",
            "severity": "VARCHAR",
            "target_minutes": "INTEGER",
            "planned_share": "DOUBLE",
            "actual_share": "DOUBLE",
            "source_file": "VARCHAR",
        },
        [
            (
                row["Ambulance Service Coverage Area"].strip(),
                row["Reporting Year"],
                row["Patient Severity"],
                whole(row["Response Time Plan (minutes)"]),
                fraction(row["Planned Response (%)"]),
                fraction(row["Performance (%)"]),
                targets[-1].name,
            )
            for row in _csv(targets[-1])
        ],
    )
    table_from_rows(
        con,
        "raw.ontario_ambulance_average",
        {"area": "VARCHAR", "year": "INTEGER", "average_seconds": "INTEGER", "source_file": "VARCHAR"},
        [
            (
                row["Ambulance Service Coverage Area"].strip(),
                row["Reporting Year"],
                seconds(row["Average Response Time"]),
                averages[-1].name,
            )
            for row in _csv(averages[-1])
        ],
    )
    replace_source(
        con,
        "core.reference_series",
        "health.ambulance_response",
        """
        SELECT 'ambulance_response_seconds' AS series, 'Toronto (city)' AS geography,
               make_date(year, 12, 31) AS period_date, average_seconds AS value, source_file
        FROM raw.ontario_ambulance_average WHERE area = 'Toronto' AND average_seconds IS NOT NULL
    """,
    )


# Sheet of the City's file of response times -> what is timed: the ambulance's way to the caller, or the
# dispatcher's search for an ambulance to send.
AMBULANCE_STAGES = {"Land Ambulance Services": "arrival", "Land Ambulance Comm. Services": "dispatch"}
# The City's yearly figures -> item in core.counts.
AMBULANCE_COUNTS = {
    "Emergency Request for Service": "Emergency calls",
    "Emergency Transport Records": "Emergency transports",
}
AMBULANCE_WAIT = "Arrival to Life Threatening Calls 90% of Time"


def _sheets(path):
    """(name, rows as dicts) of each sheet of a workbook that starts with a row of headings."""
    book = CalamineWorkbook.from_path(path)
    for name in book.sheet_names:
        heading, *rows = book.get_sheet_by_name(name).to_python()
        yield name, [dict(zip(heading, row, strict=True)) for row in rows]


def minutes_and_seconds(clock):
    """'00:13:39' as seconds, and '14:48:00' too: minutes and seconds typed as hours and minutes."""
    if clock.hour and clock.second:
        raise ValueError(f"{clock} is not a number of minutes and seconds")
    minutes, rest = (clock.hour, clock.minute) if clock.hour else (clock.minute, clock.second)
    return minutes * 60 + rest


def ambulance_incidents(files):
    """{(year, kind, priority): incidents}, each year from the newest file that has it.

    The files overlap and hold one row per incident with the first half of a postal code. Only counts are kept.
    """
    counts, read = Counter(), {}
    for path in reversed(files):
        book = CalamineWorkbook.from_path(path)
        for name in book.sheet_names:
            if not name.isdigit() or name in read:
                continue
            read[name] = path.name
            heading, *rows = book.get_sheet_by_name(name).to_python()
            kind, priority = heading.index("Incident_Type"), heading.index("Priority_Number")
            counts.update((int(name), row[kind], row[priority]) for row in rows)
    return [
        (
            year,
            None if kind == "-" else kind,
            int(priority) if priority != "" else None,
            count,
            read[str(year)],
        )
        for (year, kind, priority), count in sorted(counts.items(), key=str)
    ]


def load_toronto_ambulances(con):
    """The City's own figures for its ambulances: arrivals in time, calls, transports and incidents.

    raw.toronto_ambulance_response: the City's target and the share of calls that met it, since 2013; empty
    for a year not handed in yet. raw.toronto_ambulance_activity: calls and transports, and the time within
    which 9 of 10 life-threatening calls were reached, since 2014. raw.toronto_ambulance_incidents: incidents by
    kind and priority, since 2017. In 2025 about half of the priority 1 ("Delta") incidents are priority 4
    ("Bravo") instead, so priorities cannot be compared across that year.
    """
    response = raw_files("toronto_open_data", "ambulance_response_times", "opendata*.xlsx")
    activity = raw_files("toronto_open_data", "paramedic_performance", "opendata*.xlsx")
    incidents = raw_files("toronto_open_data", "paramedic_incidents", "opendata*.xlsx")
    if not response or not activity:
        print("note    health.toronto_ambulances: no files, skipped")
        return
    table_from_rows(
        con,
        "raw.toronto_ambulance_response",
        {
            "year": "INTEGER",
            "stage": "VARCHAR",
            "severity": "VARCHAR",
            "target_minutes": "INTEGER",
            "planned_share": "DOUBLE",
            "actual_share": "DOUBLE",
            "source_file": "VARCHAR",
        },
        [
            (
                int(row["Response Time Standard Year"]),
                AMBULANCE_STAGES[sheet],
                row["Patient Category"],
                int(row["Plan in Minutes"]),
                round(row["Plan in Percentage"], 4),
                # A year not handed in yet has no share.
                round(row["Performance in Percentage"], 4)
                if row["Performance in Percentage"] != ""
                else None,
                response[-1].name,
            )
            for sheet, rows in _sheets(response[-1])
            for row in rows
        ],
    )
    figures = next(_sheets(activity[-1]))[1]
    if unknown := {row["Pre-Hospital Emergency Care Type"] for row in figures} - {
        *AMBULANCE_COUNTS,
        AMBULANCE_WAIT,
    }:
        raise ValueError(f"new figures for Toronto's ambulances: {unknown}")
    table_from_rows(
        con,
        "raw.toronto_ambulance_activity",
        {"year": "INTEGER", "item": "VARCHAR", "value": "INTEGER", "source_file": "VARCHAR"},
        [
            (
                int(row["Year"]),
                item := row["Pre-Hospital Emergency Care Type"],
                minutes_and_seconds(row["Actual"]) if item == AMBULANCE_WAIT else int(row["Actual"]),
                activity[-1].name,
            )
            for row in figures
        ],
    )
    table_from_rows(
        con,
        "raw.toronto_ambulance_incidents",
        {
            "year": "INTEGER",
            "incident_type": "VARCHAR",
            "priority": "INTEGER",
            "incidents": "INTEGER",
            "source_file": "VARCHAR",
        },
        ambulance_incidents(incidents),
    )
    names = " ".join(f"WHEN '{name}' THEN '{item}'" for name, item in AMBULANCE_COUNTS.items())
    replace_source(
        con,
        "core.counts",
        "health.toronto_ambulances",
        f"""
        SELECT 'toronto' AS level, year::VARCHAR AS fiscal_year, make_date(year, 1, 1) AS period_start,
            make_date(year, 12, 31) AS period_end, 'year' AS grain, 'Toronto Paramedic Services' AS organization,
            CASE item {names} END AS item, 'cases' AS unit, false AS is_total, value, source_file
        FROM raw.toronto_ambulance_activity WHERE item <> '{AMBULANCE_WAIT}'
        """,
    )
    replace_source(
        con,
        "core.reference_series",
        "health.toronto_ambulances",
        f"""
        SELECT 'ambulance_90th_percentile_seconds' AS series, 'Toronto (city)' AS geography,
            make_date(year, 12, 31) AS period_date, value, source_file
        FROM raw.toronto_ambulance_activity WHERE item = '{AMBULANCE_WAIT}'
        """,
    )


CAPTION = r"Table \d+ Federal support to (.+) \(millions of dollars\)"
ALL_PROVINCES = "provinces and territories"


def _cells(row):
    return [" ".join("".join(cell.css("::text").getall()).split()) for cell in row.css("th, td")]


def major_transfers(html):
    """(province, transfer, fiscal year, dollars) from each table of the Finance page."""
    for grid in Selector(html).css("table"):
        caption = " ".join(" ".join(grid.css("caption ::text").getall()).split())
        if "Federal support to" not in caption:
            continue
        province = full_match(CAPTION, caption)[1]
        province = "Canada" if province == ALL_PROVINCES else province.removeprefix("the ")
        years = []
        for cells in map(_cells, grid.css("tr")):
            if len(cells) < 2:
                continue  # a heading or the notes, across the whole table
            if not years:
                years = cells[1:]
                continue
            # The mark of a note is printed against the name: "Canada Health Transfer1".
            transfer = cells[0].rstrip("0123456789")
            if transfer.startswith(("Total", "Per Capita")):
                continue
            for year, printed in zip(years, cells[1:], strict=True):
                # "-" is no transfer that year.
                millions = 0 if printed in ("-", "–") else int(printed.replace(",", ""))
                yield province, transfer, year, millions * 1_000_000


def load_major_transfers(con):
    """Finance Canada's major transfers by province, ten years to next year's plan.

    ``is_plan`` marks the years that had not ended when the page was changed. One-time additions
    to the Canada Health Transfer (2019-20 to 2022-23) are left out by the publisher.
    """
    files = raw_files("reports", "federal_major_transfers", "*.html")
    if not files:
        print("note: no page of federal major transfers, nothing loaded")
        return
    html = files[-1].read_text(encoding="utf-8")
    changed = Selector(html).css('meta[name="dcterms.modified"]::attr(content)').get()
    if not changed:
        raise ValueError("the page of federal major transfers no longer says when it was changed")
    found = list(major_transfers(html))
    if not found:
        raise ValueError("no table of federal major transfers on the page")
    changed_on = date.fromisoformat(changed.strip())
    table_from_rows(
        con,
        "raw.federal_major_transfers",
        {
            "province": "VARCHAR",
            "transfer": "VARCHAR",
            "fiscal_year": "VARCHAR",
            "amount": "DECIMAL(18, 2)",
            "is_plan": "BOOLEAN",
            "source_file": "VARCHAR",
        },
        [(*row, date(int(row[2][:4]) + 1, 3, 31) >= changed_on, files[-1].name) for row in found],
    )


LOADERS = {
    "institutions": load_institutions,
    "residential_care": load_residential_care,
    "population_by_age": load_population_by_age,
    "ambulance_response": load_ambulance_response,
    "toronto_ambulances": load_toronto_ambulances,
    "major_transfers": load_major_transfers,
}
