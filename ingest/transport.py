"""Transportation: transit trips and fares, transit in every municipality's return, federal funds, highway work.

None of it is added to core.spending, because each source repeats dollars that are already
there or counts something else:

- Statistics Canada's transit tables give fares taken in, not public money. Trips go to
  core.reference_series; both stay in raw.transit_monthly.
- The transit lines of the Financial Information Return are, for Toronto, the same dollars as
  legislatures.fir_toronto in core.spending, set beside the fares, grants and trips of the
  same return. For other municipalities they are money the Province partly paid.
- The two federal funds publish what is set aside for each city. The cities count the same money as
  income in their returns, and Ottawa as transfers in its accounts.
- The highway programs publish a range of cost per contract, never a cost.
"""

import csv
import io
import re
import zipfile
from datetime import date

from parsel import Selector
from python_calamine import CalamineWorkbook

from ingest.common import first_match, full_match, raw_files, replace_source, table_from_rows
from ingest.reference import DOLLARS, statcan_table

# --- Statistics Canada: trips and fares by month --------------------------------------------

TRANSIT = "Urban transit systems [485110]"
MEASURE = '"Total revenue and total passenger trips"'
# Folder -> (table, where to find the agency, place and measure in it, which rows).
TRANSIT_TABLES = {
    "transit_monthly": (
        "23-10-0251",
        "NULL",
        MEASURE,
        f"\"North American Industry Classification System (NAICS)\" = '{TRANSIT}'",
    ),
    "transit_by_agency": ("23-10-0307", '"Urban transit agency name"', MEASURE, "true"),
    "transit_monthly_before_2017": ("23-10-0078", "NULL", '"Urban transit"', "true"),
}
# The agencies of the three governments, as core.reference_series names them.
AGENCIES = {"TTC": "%(TTC)%", "Metrolinx": "Metrolinx%"}


def load_transit_monthly(con):
    """Tables 23-10-0251, 23-10-0307 and 23-10-0078: transit trips and fares, by month.

    raw.transit_monthly has one row per table, month, place and agency (NULL for all of them
    together). Revenue leaves out subsidies. The table before 2017 surveys other
    companies than the one after it (about 80% of traffic; at least 75% of revenue), so the two
    are not one series. Only Canada (from 2017),
    the TTC and Metrolinx go to core.reference_series.
    """
    parts = []
    for name, (table_id, agency, measure, rows) in TRANSIT_TABLES.items():
        with statcan_table(con, name) as file:
            if file is None:
                continue
            con.execute(f"""
                CREATE OR REPLACE TEMP TABLE {name} AS
                SELECT '{table_id}' AS table_id, CAST(REF_DATE || '-01' AS DATE) AS month,
                       GEO AS geography, {agency} AS agency,
                       CAST(max({DOLLARS}) FILTER ({measure} ILIKE '%trips%') AS BIGINT) AS trips,
                       CAST(max({DOLLARS}) FILTER ({measure} ILIKE '%revenue%') AS DECIMAL(18, 2)) AS fare_revenue,
                       '{file}' AS source_file
                FROM statcan WHERE {rows} GROUP BY ALL
            """)
            parts.append(name)
    if not parts:
        return
    union = " UNION ALL ".join(f"SELECT * FROM {part}" for part in parts)
    con.execute(f"CREATE OR REPLACE TABLE raw.transit_monthly AS SELECT * FROM ({union}) ORDER BY ALL")
    for part in parts:
        con.execute(f"DROP TABLE {part}")
    names = " ".join(f"WHEN agency ILIKE '{pattern}' THEN '{name}'" for name, pattern in AGENCIES.items())
    replace_source(
        con,
        "core.reference_series",
        "transport.transit_trips",
        f"""
        SELECT 'transit_trips' AS series, place AS geography, month AS period_date,
               CAST(trips AS DOUBLE) AS value, source_file
        FROM (SELECT *, CASE WHEN table_id = '23-10-0251' AND geography = 'Canada' THEN 'Canada'
                             WHEN table_id = '23-10-0307' THEN CASE {names} END END AS place
              FROM raw.transit_monthly)
        WHERE place IS NOT NULL AND trips IS NOT NULL
    """,
    )


# --- The TTC's own count of trips -------------------------------------------------------------

# Heading of each part of the sheet -> how it splits the same total.
RIDERSHIP_VIEWS = {"WHO": "fare", "WHERE": "vehicle", "WHEN": "day"}
RIDERSHIP_TOTAL = "SYSTEM TOTAL"


def ttc_ridership(rows):
    """(year, view, group, item, trips, is_total) from the TTC's sheet, which gives thousands of trips.

    The sheet splits the total three times: by fare, by vehicle and by kind of day. The first word of a
    part stands in the first column, that of a group in the second, and "N/A" is a fare that did not exist.
    """
    start = next(i for i, row in enumerate(rows) if "FARE MEDIA" in str(row))
    first = next(i for i, cell in enumerate(rows[start]) if re.search(r"\d{4}", str(cell)))
    years = [int(first_match(r"\d{4}", str(cell))) for cell in rows[start][first:]]
    view = group = None
    for row in rows[start + 1 :]:
        words = [" ".join(str(cell).split()) for cell in row[:first]]
        values = row[first:]
        view = next((RIDERSHIP_VIEWS[word] for word in words if word in RIDERSHIP_VIEWS), view)
        words = [word for word in words if word and word not in RIDERSHIP_VIEWS]
        if not any(isinstance(value, float) for value in values):
            group = words[-1] if words else group
            continue
        is_total = words[-1] in (RIDERSHIP_TOTAL, "SUB-TOTAL")
        for year, value in zip(years, values, strict=True):
            if isinstance(value, float):
                yield (
                    year,
                    view,
                    None if words[-1] == RIDERSHIP_TOTAL else group,
                    words[-1],
                    round(value * 1000),
                    is_total,
                )
        if is_total:
            group = None


def load_ttc_ridership(con):
    """The TTC's trips from 1985 to 2019, by fare, vehicle and kind of day: raw.ttc_ridership.

    The yearly totals go to core.reference_series. They are those of the City's return to the Province in
    the years both have (2014 to 2019), but for 2015, when the return adds free rides at the Pan Am Games.
    """
    files = raw_files("toronto_open_data", "ttc_ridership_analysis", "*.xlsx")
    if not files:
        print("note    transport.ttc_ridership: no file, skipped")
        return
    sheet = CalamineWorkbook.from_path(files[-1]).get_sheet_by_index(0).to_python()
    rows = list(ttc_ridership(sheet))
    totals = {}
    for year, view, _, item, trips, _ in rows:
        if item == RIDERSHIP_TOTAL:
            totals.setdefault(year, {})[view] = trips
    if any(len(found) != len(RIDERSHIP_VIEWS) or len(set(found.values())) > 1 for found in totals.values()):
        raise ValueError(f"{files[-1].name}: the three ways of splitting the trips do not have one total")
    table_from_rows(
        con,
        "raw.ttc_ridership",
        {
            "year": "INTEGER",
            "view": "VARCHAR",
            "part": "VARCHAR",
            "item": "VARCHAR",
            "trips": "BIGINT",
            "is_total": "BOOLEAN",
            "source_file": "VARCHAR",
        },
        [(*row, files[-1].name) for row in rows],
    )
    replace_source(
        con,
        "core.reference_series",
        "transport.ttc_ridership",
        f"""
        SELECT 'transit_trips_yearly' AS series, 'TTC' AS geography, make_date(year, 12, 31) AS period_date,
            trips::DOUBLE AS value, source_file
        FROM raw.ttc_ridership WHERE item = '{RIDERSHIP_TOTAL}' AND view = 'fare'
        """,
    )


# --- Federal money set aside for cities and towns ----------------------------------------------

FUND_COLUMNS = {
    "Province/Territory": "province",
    "Location/Lieu": "place",
    "Ultimate Recipient/": "recipient",
    "Ultimate recipient Type": "recipient_type",
}


def fund_rows(path):
    """One row per recipient and fiscal year of the fund's bilingual file, from its English columns."""
    with path.open(encoding="cp1252", newline="") as handle:
        heading, *rows = csv.reader(handle)
    places = {
        name: next(i for i, text in enumerate(heading) if text.startswith(start) and "(English" in text)
        for start, name in FUND_COLUMNS.items()
    }
    years = {i: text for i, text in enumerate(heading) if re.fullmatch(r"\d{4}-\d{4}", text.strip())}
    for row in rows:
        names = [row[i].strip() or None for i in places.values()]
        for i, year in years.items():
            if row[i].strip():
                label = f"{year.strip()[:4]}-{year.strip()[-2:]}"
                yield [*names, label, row[i].replace(",", "").replace("$", "").strip(), path.name]


def page_tables(html):
    """The rows of each table of a page of the infrastructure department, as lists of cells."""
    for grid in Selector(html).css("main table"):
        yield [
            [" ".join("".join(cell.css("::text").getall()).split()) for cell in row.css("th, td")]
            for row in grid.css("tr")
        ]


def dollars(text):
    """'$189, 201,790' -> 189201790."""
    return int(full_match(r"\$([\d, ]+)", text)[1].replace(",", "").replace(" ", ""))


def load_community_building_fund(con):
    """The Canada Community-Building Fund, once the Gas Tax Fund: what is set aside for each municipality.

    raw.community_building_fund: one row per recipient and fiscal year, from 2005-06 to next year's plan. The
    doubled years, 2019-20 and 2021-22, hold one-time additions. raw.community_building_fund_provinces: what each
    province gets, 2014-15 to 2023-24, with those additions apart (``is_top_up``); the recipients of a province
    add up to a little less, because a part pays for running the fund or goes to associations.
    """
    files = raw_files("canada_open_data", "community_building_fund", "*.csv")
    if not files:
        print("note    transport.community_building_fund: no file, skipped")
        return
    table_from_rows(
        con,
        "raw.community_building_fund",
        {
            **dict.fromkeys((*FUND_COLUMNS.values(), "fiscal_year"), "VARCHAR"),
            "amount": "DECIMAL(18, 2)",
            "source_file": "VARCHAR",
        },
        fund_rows(files[-1]),
    )
    rows = []
    for path in raw_files("reports", "federal_transit_allocations", "community-building-fund-*.html"):
        for heading, *lines in page_tables(path.read_text(encoding="utf-8")):
            for province, *amounts in lines:
                for column, amount in zip(heading[1:], amounts, strict=True):
                    # The last table ends with the sums over all years.
                    if province != "Total" and not column.startswith("Total"):
                        first, last = re.findall(r"\d{4}", column)[-2:]
                        rows.append(
                            [
                                province,
                                f"{first}-{last[-2:]}",
                                column.startswith("Budget"),
                                dollars(amount),
                                path.name,
                            ]
                        )
    table_from_rows(
        con,
        "raw.community_building_fund_provinces",
        {
            "province": "VARCHAR",
            "fiscal_year": "VARCHAR",
            "is_top_up": "BOOLEAN",
            "amount": "DECIMAL(18, 2)",
            "source_file": "VARCHAR",
        },
        rows,
    )


def load_public_transit_fund(con):
    """The Canada Public Transit Fund's baseline money for ten years, by transit service: raw.public_transit_fund."""
    files = raw_files("reports", "federal_transit_allocations", "public-transit-fund-*.html")
    if not files:
        print("note    transport.public_transit_fund: no page, skipped")
        return
    html = files[-1].read_text(encoding="utf-8")
    changed = Selector(html).css('meta[name="dcterms.modified"]::attr(content)').get()
    [[_, *rows]] = page_tables(html)
    table_from_rows(
        con,
        "raw.public_transit_fund",
        {
            "recipient": "VARCHAR",
            "province": "VARCHAR",
            "ten_year_amount": "DECIMAL(18, 2)",
            "published": "DATE",
            "source_file": "VARCHAR",
        },
        [
            [
                re.sub(r"\( | \)", lambda found: found[0].strip(), recipient),
                province,
                dollars(amount),
                changed,
                files[-1].name,
            ]
            for recipient, province, amount in rows
        ],
    )


# --- Transit in the municipalities' yearly returns ------------------------------------------

# Column of raw.ontario_municipal_transit -> line of the return. Schedule 12 is grants and fees,
# 40 costs, 10 revenue and 80D statistics. Line 0631 is conventional transit; 0632 is transit
# for people with disabilities, which Toronto has filed inside 0631 in most years.
FIR_LINES = {
    "ontario_operating_grants": "12X.L0631.C01.01",
    "canada_operating_grants": "12X.L0631.C01.02",
    "municipal_operating_grants": "12X.L0631.C01.03",
    "fares_and_fees": "12X.L0631.C01.04",
    "ontario_capital_grants": "12X.L0631.C01.05",
    "canada_capital_grants": "12X.L0631.C01.06",
    "municipal_capital_grants": "12X.L0631.C01.07",
    "interest": "40X.L0631.C01.02",
    "expenses": "40X.L0631.C01.07",  # before overhead is moved between services
    "amortization": "40X.L0631.C01.16",
    "accessible_fares_and_fees": "12X.L0632.C01.04",
    "accessible_expenses": "40X.L0632.C01.07",
    "accessible_amortization": "40X.L0632.C01.16",
    "gas_tax_operating": "10X.L4018.C01.01",
    "gas_tax_capital": "10X.L4019.C01.01",
    "gas_tax": "10X.L4020.C01.01",
    "trips": "80D.L1750.C09.01",
}
FIR_COLUMNS = {f"slc.{line}": column for column, line in FIR_LINES.items()}
FIR_WANTED = re.compile(rb"slc\.(12X\.L063|40X\.L063|10X\.L40|80D\.L1750)")
# Until 2008 the return left out depreciation and counted debt repayment as a cost.
FIR_FIRST_YEAR = 2009


def municipal_transit(path):
    """{(year, municipality id): row} of one year's file, for those with any transit line."""
    found = {}
    with zipfile.ZipFile(path) as archive, archive.open(archive.namelist()[0]) as handle:
        header = handle.readline()
        wanted = b"".join([header, *(line for line in handle if FIR_WANTED.search(line))])
    for record in csv.DictReader(io.StringIO(wanted.decode("utf-8-sig", errors="replace"))):
        record = {key.lower(): (value or "").strip() for key, value in record.items()}
        column = FIR_COLUMNS.get(record["slc"])
        if column is None or not record["amount"]:
            continue
        key = (int(record["marsyear"]), record["munid"])
        row = found.setdefault(
            key, {"municipality": record["municipality_desc"], "tier": record["tier_code"] or None}
        )
        if column in row:
            raise ValueError(f"{path.name}: {record['slc']} is there twice for {row['municipality']}")
        row[column] = record["amount"]
    return found


def load_municipal_transit(con):
    """Transit costs, fares, grants, provincial gas tax and trips of every Ontario municipality.

    raw.ontario_municipal_transit: one row per year and municipality, as filed, from 2009.
    NULL is a line left empty in the return. Trips are asked for since 2014. Never add
    municipalities' grants from each other to their costs.
    """
    rows = []
    for path in raw_files("page_links", "ontario_fir", "fir_data_*.zip"):
        if int(first_match(r"\d{4}", path.stem)) < FIR_FIRST_YEAR:
            continue
        for (year, municipality_id), row in municipal_transit(path).items():
            values = [row.get(column) for column in FIR_LINES]
            rows.append([year, municipality_id, row["municipality"], row["tier"], *values, path.name])
    if not rows:
        print("note    transport.municipal_transit: no yearly files found, skipped")
        return
    types = {
        "year": "INTEGER",
        "municipality_id": "VARCHAR",
        "municipality": "VARCHAR",
        "tier": "VARCHAR",
        **dict.fromkeys(FIR_LINES, "DECIMAL(18, 2)"),
        "source_file": "VARCHAR",
    }
    table_from_rows(con, "raw.ontario_municipal_transit", types, sorted(rows, key=lambda row: row[:2]))


# --- Ontario's highway programs -------------------------------------------------------------

COST_RANGE = re.compile(
    r"\$(\d+) to \$(\d+) (million)|\$(\d+) (million) to \$(\d+) (billion)|Over \$(\d+) (billion)"
)
SIZES = {"million": 10**6, "billion": 10**9}
SEASONS = {"winter": 2, "summer": 8}
HIGHWAY_COLUMNS = {
    "published": "DATE",
    "program": "VARCHAR",
    "work": "VARCHAR",
    "region": "VARCHAR",
    "highway": "VARCHAR",
    "location": "VARCHAR",
    "type_of_work": "VARCHAR",
    "status": "VARCHAR",
    "start_first": "INTEGER",
    "start_last": "INTEGER",
    "target_first": "INTEGER",
    "target_last": "INTEGER",
    "contract_number": "VARCHAR",
    "length_km": "DECIMAL(8, 2)",
    "cost_low": "DECIMAL(18, 2)",
    "cost_high": "DECIMAL(18, 2)",
    "engineering_status": "VARCHAR",
    "delivery_method": "VARCHAR",
    "source_file": "VARCHAR",
}


def cost_range(text):
    """'$500 million to $1 billion' -> (500000000, 1000000000); None for an open end."""
    a, b, both, c, c_size, d, d_size, over, over_size = full_match(COST_RANGE, text).groups()
    if both:
        return int(a) * SIZES[both], int(b) * SIZES[both]
    if c:
        return int(c) * SIZES[c_size], int(d) * SIZES[d_size]
    return int(over) * SIZES[over_size], None


def years_in(text):
    """First and last year of '2027' or '2028-2029'; (None, None) for words."""
    found = [int(year) for year in re.findall(r"\d{4}", text)]
    return (found[0], found[-1]) if found else (None, None)


def edition(name):
    """When the program was published, from the file's name: year and season."""
    season = first_match("|".join(SEASONS), name.lower())
    return date(int(first_match(r"20\d\d", name)), SEASONS[season], 1)


def load_highway_programs(con):
    """Ontario's northern and southern highway programs: each contract planned or under way.

    raw.ontario_highway_program. Costs are published as ranges, so there is no total. Kept out
    of core.infrastructure_projects: Ontario Builds lists some of the same work, with nothing
    to match the two by.
    """
    rows = []
    for path in raw_files("ontario_open_data", "highway_programs", "*.csv"):
        part = {"nhp": "Northern", "shp": "Southern"}[first_match("nhp|shp", path.name.lower())]
        with path.open(encoding="utf-8-sig", newline="") as handle:
            for record in csv.DictReader(handle):
                record = {key.strip(): (value or "").strip() for key, value in record.items() if key}
                low, high = cost_range(record["Estimated Cost Range"])
                rows.append(
                    [
                        edition(path.name),
                        part,
                        record["Program Type"],
                        record["Region"],
                        record["Highway"],
                        record["Location"],
                        record["Type Of Work"],
                        record["Highway Program Status"],
                        *years_in(record["Start Year"]),
                        *years_in(record["Target Completion"]),
                        record["Contract #"] or None,
                        record["Project Length (kilometers)"] or None,
                        low,
                        high,
                        record["Engineering Status"],
                        record["Delivery Method"],
                        path.name,
                    ]
                )
    if not rows:
        print("note    transport.highway_programs: no files, skipped")
        return
    table_from_rows(con, "raw.ontario_highway_program", HIGHWAY_COLUMNS, rows)


LOADERS = {
    "transit_monthly": load_transit_monthly,
    "ttc_ridership": load_ttc_ridership,
    "community_building_fund": load_community_building_fund,
    "public_transit_fund": load_public_transit_fund,
    "municipal_transit": load_municipal_transit,
    "highway_programs": load_highway_programs,
}
