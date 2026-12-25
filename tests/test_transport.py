"""Transportation loaders and queries, on small made-up files laid out like the published ones."""

import csv
import io
import re
import zipfile
from datetime import date
from decimal import Decimal

import pytest

from export.common import Database
from ingest import transport
from tracker_scrapers.base import load_sources

HIGHWAYS = """\ufeffProgram Type,Start Year,Region,Highway,Location,Type Of Work,Highway Program Status,Target Completion,Contract #,Project Length (kilometers),Estimated Cost Range,Engineering Status,Delivery Method
Expansion,2023,West,3,"Here to there, Contract 2",Widening,Underway,2027,2022-3018,15.7,$100 to $250 million,Design complete,Design-Build
Expansion,Upcoming Expansion,West,7,Kitchener,New highway,Planned,Not available,,0,Over $1 billion,Design upcoming,To be determined
Rehab,2028-2029,"North, East",11,Bridge,Bridge rehab,Planned,2028-2029,,1,$500 million to $1 billion,Design underway,Design-Bid-Build
"""
FIR_HEADER = "MARSYEAR,MUNICIPALITY_DESC,MUNID,TIER_CODE,SLC,AMOUNT"
TORONTO = ("Toronto C", "20002", "ST")
OTHER = ("Barrie C", "43042", "ST")


def zipped(path, name, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(name, text)


def statcan(raw_dir, folder, table, columns, rows):
    """A Statistics Canada table: REF_DATE, GEO, the given columns, scale and value."""
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["REF_DATE", "GEO", *columns, "SCALAR_ID", "VALUE"])
    writer.writerows(rows)
    zipped(raw_dir / "statcan" / folder / f"{table}-eng.zip", f"{table}.csv", out.getvalue())


def fir(raw_dir, year, *lines):
    """lines: (municipality, column of FIR_LINES, amount)."""
    text = "\n".join(
        [
            FIR_HEADER,
            *(
                f"{year},{name},{key},{tier},slc.{transport.FIR_LINES[c]},{a}"
                for (name, key, tier), c, a in lines
            ),
            f"{year},Toronto C,20002,ST,slc.12X.L0611.C01.01,5",  # roads: not read
        ]
    )
    zipped(
        raw_dir / "page_links" / "ontario_fir" / f"fir_data_{year}.zip", f"fir_data_{year}.csv", text + "\n"
    )


def toronto_year(raw_dir, year, *more, operating_grant=91):
    fir(
        raw_dir,
        year,
        (TORONTO, "expenses", 3000),
        (TORONTO, "amortization", 700),
        (TORONTO, "interest", 100),
        (TORONTO, "fares_and_fees", 1000),
        (TORONTO, "ontario_operating_grants", operating_grant),
        (TORONTO, "ontario_capital_grants", 150),
        (TORONTO, "canada_capital_grants", 250),
        (TORONTO, "gas_tax_operating", 91),
        (TORONTO, "gas_tax_capital", 110),
        (TORONTO, "gas_tax", 201),
        (TORONTO, "trips", 400),
        *more,
    )


NAICS = "North American Industry Classification System (NAICS)"
KIND = "Total revenue and total passenger trips"
FARES, TRIPS = "Total revenue, excluding subsidies", "Total passenger trips"


def transit_tables(raw_dir):
    urban, coaches = transport.TRANSIT, "Interurban and rural bus transportation [485210]"
    statcan(
        raw_dir,
        "transit_monthly",
        "23100251",
        [NAICS, KIND],
        [
            ["2025-04", "Canada", urban, FARES, 6, "302.6"],
            ["2025-04", "Canada", urban, TRIPS, 6, "144.2"],
            ["2025-04", "Canada", coaches, TRIPS, 6, "1.0"],
            ["2025-04", "Atlantic", urban, TRIPS, 6, "3.0"],
        ],
    )
    months = [f"{2025 + (month > 12)}-{(month - 1) % 12 + 1:02d}" for month in range(4, 17)]
    statcan(
        raw_dir,
        "transit_by_agency",
        "23100307",
        ["Urban transit agency name", NAICS, KIND],
        [
            row
            for month in months
            for row in (
                [month, "Canada", "Toronto transit commission (TTC)", urban, FARES, 3, ""],
                [month, "Canada", "Toronto transit commission (TTC)", urban, TRIPS, 3, "30000.5"],
                [month, "Canada", "Metrolinx, Greater Toronto", urban, FARES, 3, "10"],
                [month, "Canada", "Metrolinx, Greater Toronto", urban, TRIPS, 3, "2"],
            )
        ],
    )


def test_transit_trips_and_fares(con, raw_dir, rows):
    transit_tables(raw_dir)
    transport.load_transit_monthly(con)
    trips = rows(
        con, "SELECT * FROM core.reference_series WHERE period_date = '2025-04-01' ORDER BY geography"
    )
    assert [(r["geography"], r["value"], r["series"]) for r in trips] == [
        ("Canada", 144_200_000, "transit_trips"),
        ("Metrolinx", 2_000, "transit_trips"),
        ("TTC", 30_000_500, "transit_trips"),
    ]
    found = rows(con, "SELECT * FROM raw.transit_monthly WHERE month = '2025-04-01'")
    assert len(found) == 4  # coaches between cities are left out
    fares = {r["agency"] or r["geography"]: r["fare_revenue"] for r in found}
    assert fares["Canada"] == Decimal("302600000.00")
    assert fares["Toronto transit commission (TTC)"] is None  # not published: never 0


def test_transit_tables_not_downloaded(con, raw_dir, rows):
    transport.load_transit_monthly(con)
    transport.load_municipal_transit(con)
    transport.load_highway_programs(con)
    assert rows(con, "SELECT * FROM core.reference_series") == []


def test_municipal_transit(con, raw_dir, rows):
    fir(raw_dir, 2008, (TORONTO, "expenses", 1))  # counted another way: not read
    toronto_year(raw_dir, 2024, (OTHER, "fares_and_fees", 7))
    transport.load_municipal_transit(con)
    barrie, toronto = rows(con, "SELECT * FROM raw.ontario_municipal_transit ORDER BY municipality")
    assert (barrie["municipality"], barrie["fares_and_fees"], barrie["trips"]) == ("Barrie C", 7, None)
    assert (toronto["year"], toronto["expenses"], toronto["trips"]) == (2024, 3000, 400)


def test_a_line_filed_twice_is_an_error(con, raw_dir):
    toronto_year(raw_dir, 2024, (TORONTO, "trips", 1))
    with pytest.raises(ValueError, match="twice for Toronto C"):
        transport.load_municipal_transit(con)


def highway_file(raw_dir, text, name="2026_shp_-_en_-_summer.csv"):
    path = raw_dir / "ontario_open_data" / "highway_programs" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_highway_programs(con, raw_dir, rows):
    highway_file(raw_dir, HIGHWAYS)
    transport.load_highway_programs(con)
    found = {r["highway"]: r for r in rows(con, "SELECT * FROM raw.ontario_highway_program")}
    widening, new, bridge = found["3"], found["7"], found["11"]
    assert widening["location"] == "Here to there, Contract 2"
    assert (widening["program"], widening["published"]) == ("Southern", date(2026, 8, 1))
    assert (widening["cost_low"], widening["cost_high"]) == (100_000_000, 250_000_000)
    assert (widening["start_first"], widening["target_last"]) == (2023, 2027)
    # An open range has no upper end, and words are not a year.
    assert (new["cost_low"], new["cost_high"], new["target_first"]) == (1_000_000_000, None, None)
    assert (bridge["cost_low"], bridge["cost_high"]) == (500_000_000, 1_000_000_000)
    assert (bridge["target_first"], bridge["target_last"], bridge["region"]) == (2028, 2029, "North, East")


def test_an_unknown_cost_range_stops_the_loader(con, raw_dir):
    highway_file(raw_dir, HIGHWAYS.replace("Over $1 billion", "About $1 billion"))
    with pytest.raises(ValueError, match="About"):
        transport.load_highway_programs(con)


# --- Queries --------------------------------------------------------------------------------


@pytest.fixture
def query(con, tmp_path):
    """Close the loading connection and run an export query on what it holds."""

    def run(name, **params):
        con.close()
        return Database(tmp_path / "test.duckdb").rows(name, params)

    return run


def test_costs_leave_out_depreciation_and_interest(con, raw_dir, query):
    toronto_year(raw_dir, 2024)
    transport.load_municipal_transit(con)
    [year] = query("transport_transit_costs", municipality_id="20002")
    assert (year["operating_cost"], year["net_cost"]) == (2200, 1200)
    assert (year["cost_per_trip"], year["net_cost_per_trip"]) == (5.5, 3)
    assert year["share_from_fares"] == pytest.approx(1000 / 2200)


def test_funding_uses_only_years_whose_grants_hold_the_gas_tax(con, raw_dir, query):
    toronto_year(raw_dir, 2024)
    toronto_year(raw_dir, 2023, operating_grant=90)  # below the gas tax money, so it was left out
    transport.load_municipal_transit(con)
    con.execute("""INSERT INTO core.reference_series
                   VALUES ('population', 'Toronto (city)', '2024-07-01', 10, 'reference.population_toronto', NULL)""")
    found = query("transport_transit_funding", municipality_id="20002", people_place="Toronto (city)")
    assert {(r["payer"], r["purpose"]): (r["amount"], r["per_resident"]) for r in found} == {
        ("ontario", "operating"): (91, 9.1),
        ("federal", "operating"): (0, 0),
        ("city_and_other_income", "operating"): (1109, 110.9),
        ("ontario", "capital"): (150, 15),
        ("federal", "capital"): (250, 25),
    }
    assert {r["year"] for r in found} == {2024}


def test_gas_tax_shares(con, raw_dir, query):
    toronto_year(raw_dir, 2024, (OTHER, "gas_tax", 67))
    transport.load_municipal_transit(con)
    found = query("transport_gas_tax")
    assert [(r["municipality"], r["amount"], r["share"]) for r in found] == [
        ("Toronto C", 201, 0.75),
        ("Barrie C", 67, 0.25),
    ]


def test_go_subsidy_uses_complete_years_only(con, raw_dir, query):
    transit_tables(raw_dir)  # April 2025 to April 2026: one whole fiscal year and a month
    transport.load_transit_monthly(con)
    for quarter in range(5):
        con.execute(
            """INSERT INTO core.spending (level, source, period_start, period_end, grain, program, measure, amount)
               SELECT 'ontario', 'ontario.fao_spending', d, last_day(d + INTERVAL 2 MONTH), 'quarter',
                      'Metrolinx Operating Subsidies', 'actual', 120000
               FROM (SELECT (DATE '2025-04-01' + to_months(3 * ?))::DATE AS d)""",
            [quarter],
        )
    [year] = query("transport_go_subsidy")
    assert year["year_start"] == date(2025, 4, 1)
    assert (year["trips"], year["subsidy"], year["fares"]) == (24_000, 480_000, 120_000)
    assert (year["subsidy_per_trip"], year["fares_per_trip"], year["share_from_fares"]) == (20, 5, 0.2)


def test_highways_by_range(con, raw_dir, query):
    highway_file(raw_dir, HIGHWAYS)
    highway_file(raw_dir, HIGHWAYS, "2026_nhp_-_en_-_winter.csv")  # an older edition: not counted
    transport.load_highway_programs(con)
    found = query("transport_highways")
    assert [(r["work"], r["status"], r["cost_low"], r["contracts"]) for r in found] == [
        ("Expansion", "Planned", 1e9, 1),
        ("Expansion", "Underway", 1e8, 1),
        ("Rehab", "Planned", 5e8, 1),
    ]


def test_finished_late(con, query):
    con.execute("""
        CREATE TABLE raw.federal_infrastructure_projects AS
        SELECT i::VARCHAR AS project_id, 'P' || i AS title, category, 'City' AS recipient, 'ON' AS province,
               DATE '2020-01-15' AS forecast_end, actual_end::DATE AS actual_end,
               1.0::DECIMAL(18, 2) AS total_eligible_cost, 1.0::DECIMAL(18, 2) AS federal_contribution
        FROM (VALUES (1, 'Public Transit', '2021-01-01'), (2, 'Public Transit', '2020-12-31'),
                     (3, 'Public Transit', NULL), (4, 'Wastewater', '2024-01-01')) t(i, category, actual_end)
    """)
    found = query("transport_finished_late", months_late=12)
    assert [(r["project_id"], r["months_late"], r["is_late"]) for r in found] == [
        ("1", 12, True),
        ("2", 11, False),
    ]


def test_organizations_of_one_source_and_measure(con, query):
    con.execute("""
        INSERT INTO core.spending (level, source, period_start, period_end, grain, organization, sector, measure, amount)
        SELECT 'federal', source, DATE '2025-04-01', DATE '2026-03-31', 'year', 'Ferries', sector, measure, amount
        FROM (VALUES ('a', 'Transportation and infrastructure', 'actual', 5),
                     ('a', 'Transportation and infrastructure', 'actual', 2),
                     ('a', 'Transportation and infrastructure', 'authority', 9),
                     ('a', 'Health', 'actual', 50),
                     ('b', 'Transportation and infrastructure', 'actual', 7)) t(source, sector, measure, amount)
    """)
    found = query("transport_organizations", source="a", measure="actual", leaves_out=["Amortization"])
    assert found == [{"year_start": date(2025, 4, 1), "organization": "Ferries", "amount": 7.0}]


# --- What the spiders fetch -----------------------------------------------------------------


def test_airport_screening_reports_are_found():
    [site] = [s for s in load_sources()["reports"]["sites"] if s["name"] == "catsa_reports"]
    base = "https://www.catsa-acsta.gc.ca"
    for page in ("2026-annual-report", "annual-report-2024", "q2-2026-2027-quarterly-financial-report"):
        assert re.search(site["follow"], f"{base}/en/publications/{page}")
    assert not re.search(site["follow"], f"{base}/en/publications/infosource")
    assert re.search(site["files"], f"{base}/sites/default/files/2025-10/CATSA_2025%20Annual%20Report.pdf")


def test_files_robots_txt_forbids_are_only_listed():
    datasets = {d["name"]: d for d in load_sources()["canada_open_data"]["datasets"]}
    fund = datasets["community_building_fund"]
    assert fund["robots_blocked"]
    assert not fund.get("browser")  # only the owner switches that on
