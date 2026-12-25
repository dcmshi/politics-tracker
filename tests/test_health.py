"""Health loaders and queries, on small made-up files in the publishers' layouts."""

import io
import zipfile
from datetime import date

import pytest

from export.common import Database
from export.config import RAW_SOURCES
from export.sources import BASES, LICENCES, SOURCES
from ingest import health

STATCAN_COLUMNS = "REF_DATE,GEO,DGUID,{},UOM,UOM_ID,SCALAR_FACTOR,SCALAR_ID,VECTOR,COORDINATE,VALUE,STATUS,SYMBOL,TERMINATED,DECIMALS"


@pytest.fixture
def statcan_zip(raw_dir):
    """Save a StatCan table. Each row is (year, place, [dimensions], unit, scale, value)."""

    def add(folder, table, dimensions, rows):
        lines = [STATCAN_COLUMNS.format(",".join(f'"{name}"' for name in dimensions))]
        for year, place, values, unit, scale, value in rows:
            quoted = ",".join(f'"{text}"' for text in values)
            lines.append(
                f'"{year}","{place}","",{quoted},"{unit}","81","units","{scale}","v1","1.1","{value}","","","","0"'
            )
        path = raw_dir / "statcan" / folder / f"{table}-eng.zip"
        path.parent.mkdir(parents=True)
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr(f"{table}.csv", "\n".join(lines))
            archive.writestr(f"{table}_MetaData.csv", "nothing")
        path.write_bytes(buffer.getvalue())

    return add


def test_institutions_are_kept_apart_from_spending(con, rows, statcan_zip):
    flow, stock = "Transactions and other economic flows", "Stocks"
    dimensions = ["Public sector components", "Display value", "Statement of operations and balance sheet"]
    kind = "Health and social service institutions"
    statcan_zip(
        "health_institutions_finance",
        "10100018",
        dimensions,
        [
            (2024, "Ontario", [kind, flow, "Revenue [1]"], "Dollars", 6, 100),
            (2024, "Ontario", [kind, stock, "Revenue [1]"], "Dollars", 6, 100),  # the publisher's copy
            (2024, "Ontario", [kind, flow, "Expense [2]"], "Dollars", 6, 105),
            (2024, "Quebec", [kind, flow, "Expense [2]"], "Dollars", 6, 900),
        ],
    )
    health.load_institutions(con)
    found = rows(con, "SELECT line, kind, amount FROM raw.statcan_health_institutions ORDER BY line")
    assert found == [
        {"line": "Expense [2]", "kind": "flow", "amount": 105e6},
        {"line": "Revenue [1]", "kind": "flow", "amount": 100e6},
    ]
    assert rows(con, "SELECT count(*) AS n FROM core.spending") == [{"n": 0}]


def test_care_homes_by_operator_without_percentages(con, rows, statcan_zip):
    dimensions = ["North American Industry Classification System (NAICS)", "Summary statistics"]
    homes = "Nursing and residential care facilities [623]"
    statcan_zip(
        "residential_care_public",
        "13100101",
        dimensions,
        [(2023, "Ontario", [homes, "Operating revenue"], "Dollars", 6, 4.5)],
    )
    statcan_zip(
        "residential_care_private",
        "13100102",
        dimensions,
        [
            (2023, "Ontario", [homes, "Operating revenue"], "Dollars", 6, 7),
            (2023, "Ontario", [homes, "Operating profit margin"], "Percent", 0, 5.2),
        ],
    )
    health.load_residential_care(con)
    found = rows(con, "SELECT operator, line, amount FROM raw.statcan_residential_care ORDER BY operator")
    assert [(row["operator"], row["amount"]) for row in found] == [("private", 7e6), ("public", 4.5e6)]


def test_population_by_age(con, rows, statcan_zip):
    def people(year, age, value):
        return (year, "Ontario", ["Total - gender", age], "Persons", 0, value)

    statcan_zip(
        "population_by_age",
        "17100005",
        ["Gender", "Age group"],
        [
            people(2024, "65 years and older", 50),
            people(2024, "80 to 84 years", 5),
            people(2024, "85 to 89 years", 3),
            people(2024, "90 years and older", 2),
            people(1980, "80 to 84 years", 4),  # the older groups are missing: no total
            (2024, "Ontario", ["Women+", "65 years and older"], "Persons", 0, 27),
        ],
    )
    health.load_population_by_age(con)
    found = rows(con, "SELECT series, period_date, value FROM core.reference_series ORDER BY series")
    assert found == [
        {"series": "population_65_plus", "period_date": date(2024, 7, 1), "value": 50},
        {"series": "population_80_plus", "period_date": date(2024, 7, 1), "value": 10},
    ]


@pytest.mark.parametrize(
    ("printed", "value"),
    [("83.30%", 0.833), ("0.75", 0.75), ("80%", 0.8), ("TBD", None), ("", None), (None, None), ("80", None)],
)
def test_fraction(printed, value):
    assert health.fraction(printed) == value


def test_ambulance_response(con, rows, raw_dir):
    folder = raw_dir / "ontario_open_data" / "ambulance_response_times"
    folder.mkdir(parents=True)
    # The publisher leaves a space after a heading and after some times.
    (folder / "paramedic_services_response_time_plans_and_performance.csv").write_text(
        "Ambulance Service Coverage Area,Reporting Year,Patient Severity ,Response Time Plan (minutes),Planned Response (%),Performance (%)\n"
        "Toronto,2023,CTAS 1,8,0.75,TBD\nToronto,2022,CTAS 1,8,0.75,83.30%\nYork Region,2022,SCA,6,60.00%,No data available\n",
        encoding="utf-8",
    )
    (folder / "population_estimates_land_area_population_density_and_average_response_times.csv").write_text(
        "Ambulance Service Coverage Area,Reporting Year,Population Estimate,Average Response Time\n"
        'Toronto,2022,"2,974,293",TBD\nToronto,2021,2988408,6 min 58 sec \nYork Region,2021,1200000,7 min 1 sec\n',
        encoding="utf-8",
    )
    health.load_ambulance_response(con)
    found = rows(
        con, "SELECT area, year, planned_share, actual_share FROM raw.ontario_ambulance_response ORDER BY ALL"
    )
    assert found == [
        {"area": "Toronto", "year": 2022, "planned_share": 0.75, "actual_share": 0.833},
        {"area": "Toronto", "year": 2023, "planned_share": 0.75, "actual_share": None},
        {"area": "York Region", "year": 2022, "planned_share": 0.6, "actual_share": None},
    ]
    series = rows(con, "SELECT series, geography, value FROM core.reference_series")
    assert series == [{"series": "ambulance_response_seconds", "geography": "Toronto (city)", "value": 418}]


def transfers_page(changed='<meta name="dcterms.modified" content="2026-12-11"/>'):
    def grid(caption, total, health_line):
        return f"""<table><caption>{caption} (millions of dollars)</caption>
            <tr><th></th><th>2025-26</th><th>2026-27</th></tr><tr><th colspan="3">Major Transfers<sup>1</sup></th></tr>
            <tr><th>Canada Health Transfer<sup>2</sup></th><td>{health_line[0]}</td><td>{health_line[1]}</td></tr>
            <tr><th>Equalization</th><td>546</td><td>-</td></tr>
            <tr><th>Total - Federal Support</th><td>{total}</td><td>{total}</td></tr>
            <tr><th>Per Capita Allocation (dollars)</th><td>1,767</td><td>1,828</td></tr>
            <tr><td colspan="3">See additional notes. 1 Of 2025-26.</td></tr></table>"""

    return (
        f"<html><head>{changed}</head><body>"
        + grid("Table 1 <br>Federal support to provinces and territories", "104,000", ("54,685", "57,419"))
        + grid("Table 7 Federal support to Ontario", "28,647", ("21,313", "22,339"))
        + "<table><caption>Something else</caption><tr><td>1</td><td>2</td></tr></table></body></html>"
    )


@pytest.fixture
def save_transfers(raw_dir):
    def save(html):
        folder = raw_dir / "reports" / "federal_major_transfers"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "major-federal-transfers.html").write_text(html, encoding="utf-8")

    return save


def test_major_transfers(con, rows, save_transfers):
    save_transfers(transfers_page())
    health.load_major_transfers(con)
    found = rows(
        con,
        "SELECT * EXCLUDE (source_file) FROM raw.federal_major_transfers WHERE province = 'Ontario' ORDER BY ALL",
    )
    assert [(row["transfer"], row["fiscal_year"], int(row["amount"]), row["is_plan"]) for row in found] == [
        ("Canada Health Transfer", "2025-26", 21_313_000_000, False),
        ("Canada Health Transfer", "2026-27", 22_339_000_000, True),
        ("Equalization", "2025-26", 546_000_000, False),
        ("Equalization", "2026-27", 0, True),
    ]
    assert rows(con, "SELECT DISTINCT province FROM raw.federal_major_transfers ORDER BY 1") == [
        {"province": "Canada"},
        {"province": "Ontario"},
    ]


def test_major_transfers_stop_when_the_page_changes(con, save_transfers):
    save_transfers(transfers_page(changed=""))
    with pytest.raises(ValueError, match="no longer says"):
        health.load_major_transfers(con)
    save_transfers(
        '<head><meta name="dcterms.modified" content="2026-12-11"/></head><table><caption>x</caption></table>'
    )
    with pytest.raises(ValueError, match="no table"):
        health.load_major_transfers(con)


def test_nothing_downloaded_loads_nothing(con, rows, raw_dir, capsys):
    for load in health.LOADERS.values():
        load(con)
    assert capsys.readouterr().out.count("nothing loaded") == 6  # the care homes are two tables
    assert rows(con, "SELECT count(*) AS n FROM core.reference_series") == [{"n": 0}]


def test_every_health_source_is_described():
    for name in health.LOADERS:
        source = SOURCES[f"health.{name}"]
        assert source["licence"] in LICENCES and source["caveat"]
        # Money is only in schema raw, so its years have to be listed for it.
        assert source["basis"] not in BASES or f"health.{name}" in RAW_SOURCES


# --- Queries ----------------------------------------------------------------------


@pytest.fixture
def query(con, tmp_path):
    """Run an export query on what the test has loaded."""

    def run(name, params=None, setup=()):
        con.close()
        db = Database(tmp_path / "test.duckdb")
        db.setup(*setup)
        found = db.rows(name, params)
        db.con.close()
        return found

    return run


def add_prices_and_people(con):
    for year, prices, people in ((2022, 100, 1000), (2025, 110, 1100)):
        for series, value in (("cpi", prices), ("population", people)):
            con.execute(
                "INSERT INTO core.reference_series VALUES (?, 'Ontario', ?, ?, 'test', 'x')",
                [series, date(year, 7, 1), value],
            )


def pay_hospital(con, payee, year, amount, program="Operation Of Hospitals"):
    con.execute(
        """INSERT INTO core.payments (level, source, fiscal_year, period_start, period_end, organization, program, payee, amount)
           VALUES ('ontario', 'ontario.payments', ?, ?, ?, 'Ministry of Health', ?, ?, ?)""",
        [str(year), date(year, 4, 1), date(year + 1, 3, 31), program, payee, amount],
    )


def test_hospital_change_after_inflation_and_population(con, query):
    add_prices_and_people(con)
    pay_hospital(con, "St Joseph's Hospital", 2022, 100)
    pay_hospital(con, "St Joseph'S Hospital", 2025, 121)  # one hospital, spelled in two ways
    pay_hospital(con, "Old Name Hospital", 2022, 50)
    pay_hospital(con, "New Name Health", 2025, 60)
    pay_hospital(con, "St Joseph'S Hospital", 2025, 999, program="Major Hospital Projects")
    found = query("health_hospitals", {"first": date(2022, 4, 1)}, setup=["vendor_key", "named"])
    newest = {row["hospital"]: row for row in found if row["year_start"] == date(2025, 4, 1)}
    joined = newest["St Joseph's Hospital"]  # as the site prints it
    assert joined["amount"] == 121 and joined["change"] == pytest.approx(0.21)
    # Prices and people each rose by a tenth, which is all of the increase.
    assert joined["real_change_per_person"] == pytest.approx(0)
    assert newest["New Name Health"]["change"] is None
    assert len(found) == 4


def test_transfer_beside_health_spending(con, query):
    con.execute("""CREATE TABLE raw.federal_transfers_by_province AS SELECT * FROM (VALUES
        ('2008-09', 'Ontario', 'Canada health transfer and Canada social transfer', 13.0),
        ('2024-25', 'Ontario', 'Canada Health Transfer', 20.0), ('2024-25', 'Quebec', 'Canada Health Transfer', 11.0),
        ('2025-26', 'Ontario', 'Canada Health Transfer', 21.0)) AS t(fiscal_year, province, transfer, amount)""")
    con.execute("""INSERT INTO core.spending (level, source, period_start, period_end, grain, sector, measure, amount) VALUES
        ('ontario', 'ontario.ministry_statements', '2024-04-01', '2025-03-31', 'year', 'Health', 'actual', 60),
        ('ontario', 'ontario.ministry_statements', '2024-04-01', '2025-03-31', 'year', 'Health', 'actual', 20),
        ('ontario', 'ontario.ministry_statements', '2024-04-01', '2025-03-31', 'year', 'Health', 'revenue', 5),
        ('ontario', 'ontario.fao_spending', '2024-04-01', '2025-03-31', 'year', 'Health', 'actual', 70)""")
    found = query("health_ontario_year")
    assert [
        (row["year_start"].year, row["health_transfer"], row["spending"], row["transfer_share"])
        for row in found
    ] == [
        (2024, 20, 80, 0.25),
        (2025, 21, None, None),  # no accounts yet: unknown, not 0
    ]


def test_city_services_are_counted_as_city_spending(con, query):
    con.execute("""CREATE TABLE raw.fir_toronto AS SELECT 'currency' AS datatype_desc, 'x' AS schedule_column_desc, * FROM (VALUES
        ('2025', 'slc.40X.L1010.C01.07', 'Public health services', '250'),  -- before adjustments
        ('2025', 'slc.40X.L1010.C01.11', 'Public health services', '290'),
        ('2025', 'slc.40X.L1010.C01.16', 'Public health services', '10'),
        ('2025', 'slc.12X.L1010.C01.01', 'Public health services', '170'),
        ('2025', 'slc.51A.L1010.C01.07', 'Something else', '7'),
        ('2025', 'slc.40X.L0631.C01.07', 'Transit', '900')) AS t(marsyear, slc, schedule_line_desc, amount)""")
    assert query("health_city_services") == [
        {
            "year_start": date(2025, 1, 1),
            "line": "1010",
            "service": "Public health services",
            "cost": 240,
            "from_province": 170,
            "from_ottawa": None,
            "fees": None,
        }
    ]
