"""How figures are counted: one basis per source, the same totals everywhere, and why others differ."""

from datetime import date

import duckdb
import pytest

from export.common import Database, Deflator, missing_years, year_label, year_ranges
from export.config import GOVERNMENTS, RAW_LISTS, RAW_SOURCES
from export.pages.explore import EXPLORERS
from export.sources import BASES, SOURCES
from ingest import accountability, common, federal
from ingest.common import connect

COLUMNS = "(level, source, fiscal_year, period_start, period_end, grain, organization, category, sector, measure, amount)"
HOUSING = "Social services and housing"


def year_rows(level, source, years, amounts, measure="actual"):
    """One row per year and (organization, category, sector, dollars), April years unless Toronto."""
    month = 1 if level == "toronto" else 4
    values = ", ".join(
        f"('{level}', '{source}', '{year_label(date(year, month, 1))}', DATE '{year}-{month:02d}-01', "
        f"(DATE '{year}-{month:02d}-01' + INTERVAL 1 YEAR - INTERVAL 1 DAY)::DATE, 'year', '{organization}', "
        f"'{category}', '{sector}', '{measure}', {amount})"
        for year in years
        for organization, category, sector, amount in amounts
    )
    return f"INSERT INTO core.spending {COLUMNS} VALUES {values}"


SECTORS = (
    "CREATE OR REPLACE TABLE core.sectors AS SELECT * FROM (VALUES ('Health', 1), "
    f"('{HOUSING}', 2), ('Debt charges', 3)) t(sector, sort_order)"
)
# Interest is filed under the service it was borrowed for; depreciation is a tenth of the total.
CITY = year_rows(
    "toronto",
    "legislatures.fir_toronto",
    range(2010, 2026),
    [
        ("Public housing", "Materials", HOUSING, 40e6),
        ("Public housing", "Interest on Long Term Debt", HOUSING, 10e6),
        ("Clinics", "Materials", "Health", 40e6),
        ("Clinics", "Amortization", "Health", 10e6),
    ],
)
PRICES = """
    INSERT INTO core.reference_series
    SELECT series, place, day::DATE, CASE series WHEN 'cpi' THEN 100 ELSE 1000 END, 'x', 'x'
    FROM range(DATE '2008-01-01', DATE '2026-04-01', INTERVAL 1 MONTH) AS t(day),
        (VALUES ('cpi', 'Toronto'), ('cpi', 'Canada'), ('cpi', 'Ontario'), ('population', 'Toronto (city)'),
            ('population', 'Canada'), ('population', 'Ontario')) AS s(series, place)"""


@pytest.fixture
def export_with(tmp_path, run_export):
    def build(only, *statements):
        con = connect(tmp_path / "test.duckdb")
        for statement in statements:
            con.execute(statement)
        con.close()
        return run_export("--only", only)[1]

    return build


# --- One basis per source ---------------------------------------------------------------


def test_every_way_of_counting_is_described():
    assert {info["basis"] for info in SOURCES.values()} - {None} <= set(BASES)
    for level, government in GOVERNMENTS.items():
        assert {*government.ways, government.sectors_by} <= set(BASES), level
        # A way must be countable, or it could not be set beside the others.
        assert all(BASES[way].source for way in government.ways)
        # What the explorer adds up is one of the ways its totals are compared with.
        assert SOURCES[EXPLORERS[level].organizations]["basis"] in government.ways
    assert {*RAW_SOURCES, *RAW_LISTS} <= set(SOURCES)
    assert len({basis.label for basis in BASES.values()}) == len(BASES)


def dollars_without_a_basis(value, path=""):
    """Places in a page that state dollars and do not say how they are counted."""
    if isinstance(value, list):
        return [
            found for i, item in enumerate(value) for found in dollars_without_a_basis(item, f"{path}[{i}]")
        ]
    if not isinstance(value, dict):
        return []
    sources = value.get("sources") or ([value["source"]] if isinstance(value.get("source"), dict) else [])
    missing = [path] if value.get("unit") == "cad" and not any(ref["basis"] for ref in sources) else []
    return missing + [
        found for key, item in value.items() for found in dollars_without_a_basis(item, f"{path}.{key}")
    ]


def test_every_block_of_dollars_says_how_it_is_counted(export_with):
    pages = export_with(
        "overview,toronto,sectors",
        SECTORS,
        CITY,
        PRICES,
        year_rows(
            "toronto", "toronto.operating_budget", [2025], [("Clinics", "x", "Health", 90e6)], "budget"
        ),
        year_rows("toronto", "toronto.capital_budget", [2025], [("Clinics", "x", "Health", 9e6)], "budget"),
    )
    assert dollars_without_a_basis(pages) == []
    assert pages["toronto"]["answer_counted"]["bases"][0]["label"] == BASES["city_spending"].label


# --- One treatment of depreciation and public housing -------------------------------------


def test_toronto_has_one_total_on_every_page(export_with):
    pages = export_with("overview,toronto,toronto_finances,sectors", SECTORS, CITY, PRICES)
    (panel,) = pages["overview"]["per_hundred"]["panels"]
    assert panel["total"] == 90_000_000  # everything but depreciation, public housing included
    for page in ("overview", "toronto"):
        assert next(s["value"] for s in pages[page]["stats"] if "spending" in s["key"]) == panel["total"]
    line = pages["overview"]["spending_by_level"]["nominal"][0]["points"]
    assert line == pages["toronto"]["annual_spending"]["nominal"][0]["points"]
    # Shares and sector amounts are the same wherever a sector is shown. Interest is on its own.
    share = pages["toronto"]["sector_share"]
    assert {series["key"]: series["points"][-1][1] for series in share["series"]} == {
        "health": 40_000_000,
        "social_services_and_housing": 40_000_000,
        "debt_charges": 10_000_000,
    }
    assert {row["sector"]: row["toronto"] for row in pages["sectors"]["by_government"]["rows"]} == {
        series["key"]: series["points"][-1][1] for series in share["series"]
    }
    # Only the filed accounts keep depreciation, and they say so.
    filed = pages["toronto_finances"]["annual_accounts"]
    assert filed["nominal"][0]["points"][-1][1] == 100_000_000
    assert filed["sources"][0]["basis"]["label"] == BASES["city_accounts"].label
    (note,) = [row for row in pages["toronto_finances"]["differences"] if row["about"] == "annual_accounts"]
    assert [(row["amount"], row["here"]) for row in note["rows"]] == [
        (100_000_000, True),
        (90_000_000, False),
    ]


def test_a_change_in_how_housing_is_counted_cuts_only_what_it_touches(export_with):
    toronto = export_with("toronto", SECTORS, CITY, PRICES)["toronto"]
    cut = {(event["series_key"], event["date"][:4]) for event in toronto["sector_spending"]["events"]}
    assert cut == {("social_services_and_housing", "2013"), ("social_services_and_housing", "2023")}
    assert [event["date"][:4] for event in toronto["annual_spending"]["events"]] == ["2013", "2023"]
    assert "between 2023 and 2025" in toronto["answer"]


# --- Why other figures differ ----------------------------------------------------------------


def test_differences_set_the_figure_used_here_first(export_with):
    months = f"""
        INSERT INTO core.spending {COLUMNS}
        SELECT 'federal', 'federal.fiscal_monitor', NULL, d::DATE, last_day(d::DATE), 'month', NULL, category, NULL, 'actual', amount
        FROM range(DATE '2024-04-01', DATE '2025-09-01', INTERVAL 1 MONTH) AS t(d),
            (VALUES ('Program expenses', 45e9), ('Public debt charges', 5e9)) AS c(category, amount)"""
    pages = export_with(
        "federal",
        SECTORS,
        PRICES,
        months,
        year_rows(
            "federal",
            "reference.cofog_component",
            [2024],
            [("x", "x", "Health", 500e9), ("x", "x", "Debt charges", 50e9)],
        ),
        year_rows(
            "federal",
            "federal.infobase_object",
            [2024],
            [
                ("Finance", "Public debt charges", "Health", 40e9),
                ("Finance", "Transfer payments", "Health", 160e9),
            ],
        ),
    )
    federal = pages["federal"]
    # The unfinished year is not a year's total.
    assert (federal["stats"][0]["value"], federal["stats"][0]["period_label"]) == (600_000_000_000, "2024-25")
    found = {(row["about"], row["subject"]): row["rows"] for row in federal["differences"]}
    total = found["sector_share", "Federal spending in total"]
    assert [(row["amount"], row["here"]) for row in total] == [
        (550_000_000_000, True),
        (600_000_000_000, False),
    ]
    # Three counts of interest, each with its share of its own total.
    interest = found["spending_by_type", "Federal spending on interest"]
    assert [(row["amount"], row["share"]) for row in interest] == [
        (40_000_000_000, 0.2),
        (60_000_000_000, 0.1),
        (50_000_000_000, 0.0909),
    ]


def test_nothing_is_explained_when_there_is_only_one_count(export_with):
    overview = export_with("overview", SECTORS, PRICES, CITY.replace("'Amortization'", "'Materials'"))[
        "overview"
    ]
    assert overview["per_hundred"]
    assert overview["differences"] == []


def test_about_lists_every_way_side_by_side(export_with):
    groups = export_with("about", SECTORS, CITY)["about"]["counting"]
    (toronto,) = groups
    assert [(row["basis"]["label"], row["amount"]) for row in toronto["ways"]] == [
        (BASES["city_spending"].label, 90_000_000),
        (BASES["city_accounts"].label, 100_000_000),
    ]


# --- What the data says about itself ------------------------------------------------------------


def test_missing_years_are_read_from_the_data(export_with):
    def rows(years, measure):
        return year_rows(
            "ontario", "ontario.ministry_statements", years, [("Health", "x", "Health", 5e9)], measure
        )

    def caveat(*statements):
        page = export_with("ontario_finances", *statements)["ontario_finances"]
        return page["annual_accounts"]["sources"][0]["caveat"]

    assert "no revenue for 2014-15 to 2015-16, 2020-21." in caveat(
        SECTORS, rows(range(2014, 2022), "actual"), rows([2016, 2017, 2018, 2019, 2021], "revenue")
    )
    # Loading the missing years is enough to change the sentence.
    assert "no revenue" not in caveat(rows([2014, 2015, 2020], "revenue"))


def test_years_in_words():
    years = [date(year, 4, 1) for year in (2014, 2015, 2016, 2019)]
    assert year_ranges(years) == "2014-15 to 2016-17, 2019-20"
    assert year_ranges([date(2016, 1, 1)]) == "2016"
    assert missing_years([date(2015, 1, 1)], [date(2014, 1, 1), date(2015, 1, 1)]) == "2014"


def test_repeated_grants_are_counted_and_said(export_with):
    grant = "'Dept', 'Fund', 'A school', DATE '2024-05-01', DATE '2025-05-01', 'Books'"
    contracts = export_with(
        "contracts",
        f"""INSERT INTO core.grants (level, source, grant_id, organization, program, recipient, agreement_date, end_date,
                description, value)
            SELECT 'federal', 'federal.grants', id, {grant}, amount
            FROM (VALUES ('g1', 3e6), ('g2', 3e6), ('g3', 3e6), ('g4', 4e6)) AS t(id, amount)""",
        "INSERT INTO core.contracts (level, source, contract_id, organization, vendor, contract_date, value, procurement_method) "
        "SELECT 'federal', 'federal.contracts', i, 'Dept', 'V', DATE '2024-04-01' + (i * 30)::INTEGER, 1e6, 'competitive' FROM range(24) t(i)",
    )["contracts"]
    for block in ("grants_by_year", "grants_by_organization", "top_recipients", "grants"):
        assert (
            "2 agreements of $1 million or more, worth $6 million" in contracts[block]["sources"][0]["caveat"]
        )


def test_records_dated_ahead_move_no_date(export_with):
    pages = export_with(
        "about,contracts",
        "INSERT INTO core.load_log VALUES ('federal.grants', 'core.grants', 3, TIMESTAMP '2025-06-01'), "
        "('toronto.community_grants', 'core.grants', 2, TIMESTAMP '2025-06-01')",
        """INSERT INTO core.grants (level, source, grant_id, agreement_date, value) VALUES
            ('federal', 'federal.grants', 'g1', '2024-05-01', 1), ('federal', 'federal.grants', 'g2', '2025-05-20', 1),
            ('federal', 'federal.grants', 'typo', '2052-05-20', 1),
            ('toronto', 'toronto.community_grants', 'c1', '2025-01-01', 1),
            ('toronto', 'toronto.community_grants', 'c2', '2028-01-01', 1)""",
    )
    rows = {row["source"]: row for row in pages["about"]["sources"]}
    assert (rows["federal.grants"]["data_through"], rows["federal.grants"]["dated_ahead"]) == (
        "2025-05-20",
        1,
    )
    assert rows["federal.grants"]["covers"] == "2024-25 to 2025-26"
    years = [line for line in pages["contracts"]["grants_by_year"]["nominal"] if line["key"] == "toronto"]
    assert [day for day, _ in years[0]["points"]] == ["2025-01-01"]


def test_a_budget_for_a_year_not_over_is_not_data_up_to_its_last_day(export_with):
    pages = export_with(
        "about,toronto",
        "INSERT INTO core.load_log VALUES ('toronto.operating_budget', 'core.spending', 1, TIMESTAMP '2026-06-01')",
        """INSERT INTO core.spending (level, source, fiscal_year, period_start, period_end, grain, organization, measure, amount)
            SELECT 'toronto', 'toronto.operating_budget', y::VARCHAR, make_date(y, 1, 1), make_date(y, 12, 31), 'year',
                'Parks', 'budget', 5e6 FROM (VALUES (2025), (2026)) AS t(y)""",
    )
    (row,) = pages["about"]["sources"]
    assert (row["covers"], row["data_through"]) == ("2025 to 2026", None)
    source = pages["toronto"]["spending_timeline"]["sources"][0]
    assert (source["covers"], source["as_of"]) == ("2025 to 2026", None)


def test_a_year_the_price_index_only_starts_in_has_no_average():
    con = duckdb.connect()
    con.execute("CREATE SCHEMA core")
    con.execute("""
        CREATE TABLE core.reference_series AS
        SELECT 'cpi' AS series, 'Ontario' AS geography, d::DATE AS period_date, 100.0 AS value
        FROM range(DATE '1978-09-01', DATE '1981-01-01', INTERVAL 1 MONTH) t(d)""")
    deflator = Deflator(con)
    assert deflator.prices("ontario", date(1978, 1, 1), date(1978, 12, 31)) is None
    assert deflator.prices("ontario", date(1979, 1, 1), date(1979, 12, 31)) == 100


# --- Advance contract award notices ----------------------------------------------------------------

METHODS = """
    INSERT INTO core.contracts (level, source, contract_id, organization, vendor, contract_date, value, procurement_method)
    SELECT 'federal', 'federal.contracts', 'c' || i, 'Dept', 'V' || i, last_day((DATE '2019-04-01' + to_months((i // 10)::INTEGER))::DATE),
        2e6, CASE WHEN i % 10 < 5 THEN 'competitive' WHEN i % 10 < 8 THEN 'non_competitive' WHEN i % 10 = 8 THEN 'advance_notice' ELSE 'unknown' END
    FROM range(0, 720) t(i)"""


def test_advance_notices_are_a_band_of_their_own(export_with):
    contracts = export_with("contracts", METHODS)["contracts"]
    for block in ("count_by_method", "value_by_method"):
        parts = {series["key"]: series["points"][-1][1] for series in contracts[block]["series"]}
        whole = sum(parts.values())
        assert {key: round(part / whole, 1) for key, part in parts.items()} == {
            "competitive": 0.5,
            "advance_notice": 0.1,
            "non_competitive": 0.3,
            "unknown": 0.1,
        }
    # Three of the nine with a stated method. The notices are in the nine, not in the three.
    share = contracts["non_competitive_share"]
    assert share["nominal"][0]["points"][-1][1] == 0.3333
    assert "with another 11% awarded after an advance notice" in share["headline"]
    (row,) = contracts["organizations"]["rows"]
    assert (row["non_competitive_share"], row["advance_notice_share"]) == (0.3333, 0.1111)


def test_the_signal_gives_the_figure_both_ways(export_with):
    names = "INSERT INTO core.organization_names (level, published_name, name_key, relation) VALUES ('federal', 'Dept', 'dept', 'unmatched')"
    methods = METHODS.replace("i % 10 < 5", "i % 10 < 3")
    flags = export_with("flags", accountability.TABLES, names, methods)["flags"]
    (info,) = [signal for signal in flags["signals"] if signal["id"] == "no_competition"]
    assert "advance notice" in info["rule"] and info["other_reading"]
    (block,) = [b for row in flags["initiatives"] for b in row["signals"] if b["signal"] == "no_competition"]
    assert (block["metric"], block["other"]["metric"]) == (0.5556, 0.6667)
    assert block["amount"] < block["other"]["amount"]


def test_the_loader_keeps_the_publishers_code_apart(con, add_raw):
    path = add_raw("contracts.csv", "canada_open_data", "contracts", "contracts.csv")
    text = path.read_text(encoding="utf-8-sig")
    assert ",TN," in text
    path.write_text(text.replace(",TN,", ",AC,"), encoding="utf-8")
    federal.load_contracts(con)
    found = con.execute(
        "SELECT procurement_method, method_detail FROM core.contracts WHERE vendor = 'Sample Software Ltd.'"
    ).fetchone()
    assert found == ("advance_notice", "AC; limited tendering reason 05")


def test_older_database_gets_the_new_list_of_methods(tmp_path):
    path = tmp_path / "old.duckdb"
    con = common.connect(path)
    schema = common.SCHEMA_SQL.read_text(encoding="utf-8")
    start = schema.index("CREATE TABLE IF NOT EXISTS core.contracts")
    table = schema[start : schema.index(";", start)]
    con.execute("DROP TABLE core.contracts")
    con.execute(table.replace("'advance_notice', ", ""))
    add = "INSERT INTO core.contracts (level, source, contract_id, value, procurement_method) VALUES ('federal', 'x', ?, 5, ?)"
    con.execute(add, ["c1", "competitive"])
    with pytest.raises(duckdb.ConstraintException):
        con.execute(add, ["c2", "advance_notice"])
    con.close()

    con = common.connect(path)
    con.execute(add, ["c2", "advance_notice"])
    assert con.execute("SELECT contract_id FROM core.contracts ORDER BY 1").fetchall() == [("c1",), ("c2",)]
    with pytest.raises(duckdb.ConstraintException):
        con.execute(add, ["c3", "guess"])
    assert not con.execute("SELECT 1 FROM duckdb_tables() WHERE table_name LIKE '%_before'").fetchall()
    con.close()


# --- Sources that fill no standard table ----------------------------------------------------------------


def test_all_governments_together_takes_interest_out_of_general_services(export_with):
    overview = export_with(
        "overview",
        """CREATE TABLE raw.cofog AS SELECT '10-10-0005' AS table_id, 2024 AS ref_year, 'Canada' AS geography,
            'Consolidated Canadian general government' AS component, * FROM (VALUES
            ('701', true, 'General government', 30e9), ('7017', false, 'Debt charges', 10e9), ('707', true, 'Health', 70e9)
        ) AS t(function_code, is_top_level, sector, amount)""",
    )["overview"]
    block = overview["all_governments"]
    assert [(row["label"], row["value"]) for row in block["rows"]] == [
        ("Health", 70_000_000_000),
        ("General government", 20_000_000_000),
        ("Debt charges", 10_000_000_000),
    ]
    assert (
        block["headline"]
        == "All governments in Canada together spent $100 billion in 2024-25, 70% of it on health"
    )


def test_health_forecasts_are_marked_and_stay_out_of_the_headline(export_with):
    ontario = export_with(
        "ontario",
        PRICES,
        """CREATE TABLE raw.cihi_ontario_health_spending AS
            SELECT y::INTEGER AS year, y > 2023 AS is_forecast, 'Provincial Government' AS payer, 'Total' AS use_of_funds,
                CASE WHEN y > 2023 THEN 9e9 ELSE 1e9 END AS current_dollars FROM range(2010, 2026) t(y)""",
    )["ontario"]
    chart = ontario["provincial_health"]
    assert (chart["partial_after"], chart["partial_label"]) == ("2024-01-01", "Forecast")
    assert "stayed about the same after inflation between 2010 and 2023" in chart["headline"]


def test_small_purchases_are_context_not_a_band(export_with):
    contracts = export_with(
        "contracts",
        METHODS,
        """CREATE TABLE raw.federal_small_contracts AS SELECT * FROM (VALUES
            (2024, 'a', 'Dept A', 'goods', 10, 1000.0, 50.0), (2024, 'a', 'Dept A', 'acquisition_card', 30, 3000.0, NULL),
            (2024, 'b', 'Dept B', 'goods', 5, 500.0, 0.0), (2025, 'b', 'Dept B', 'goods', 1, 9.0, 0.0)
        ) AS t(year, owner_org, organization, kind, number, original_value, amendment_value)""",
    )["contracts"]
    # Only one of the two departments has published 2025.
    rows = [
        (r["fiscal_year"], r["organization"], r["contracts"], r["value"], r["card_share"])
        for r in contracts["small_contracts"]["rows"]
    ]
    assert rows == [("2024", "Dept A", 40, 4050, 0.75), ("2024", "Dept B", 5, 500, 0.0)]
    assert "45 of them, worth $4,550, in 2024" in contracts["size_bands"]["sources"][0]["caveat"]


def test_each_table_of_a_source_counts_apart_for_its_years(con, tmp_path):
    con.execute("""INSERT INTO core.lobbying_registrations (level, source, registration_id, changed_date)
        SELECT 'federal', 'lobbying.federal', day::VARCHAR, day FROM unnest([DATE '1997-05-01', DATE '2020-05-01']) t(day)""")
    # A thousand contacts in one year do not make the registrations of another a stray date.
    con.execute("""INSERT INTO core.lobbying_communications (level, source, communication_id, contact_date)
        SELECT 'federal', 'lobbying.federal', n::VARCHAR, if(n = 0, DATE '2008-05-01', DATE '2020-05-01') FROM range(1000) t(n)""")
    con.close()
    covered = Database(tmp_path / "test.duckdb").coverage["lobbying.federal"]
    assert [day.year for day in covered] == [1997, 2020]
