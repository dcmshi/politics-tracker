"""The transportation and health pages, and the two transit signals, from small made-up databases."""

import json
from datetime import date

import pytest

from export.common import Database
from export.config import MIN_TRIPS, SIGNAL_RULES
from export.pages.transport import place_name
from export.signals import SIGNALS, signal_rows
from ingest import reports
from ingest.common import connect

TORONTO = "20002"
FIR_COLUMNS = """year INTEGER, municipality_id VARCHAR, municipality VARCHAR, tier VARCHAR,
    ontario_operating_grants DECIMAL(18, 2), canada_operating_grants DECIMAL(18, 2), municipal_operating_grants DECIMAL(18, 2),
    fares_and_fees DECIMAL(18, 2), ontario_capital_grants DECIMAL(18, 2), canada_capital_grants DECIMAL(18, 2),
    municipal_capital_grants DECIMAL(18, 2), interest DECIMAL(18, 2), expenses DECIMAL(18, 2), amortization DECIMAL(18, 2),
    accessible_fares_and_fees DECIMAL(18, 2), accessible_expenses DECIMAL(18, 2), accessible_amortization DECIMAL(18, 2),
    gas_tax_operating DECIMAL(18, 2), gas_tax_capital DECIMAL(18, 2), gas_tax DECIMAL(18, 2), trips DECIMAL(18, 2), source_file VARCHAR"""
TRANSIT = f"CREATE TABLE raw.ontario_municipal_transit ({FIR_COLUMNS})"


def transit(year, cost, fares, trips, municipality=TORONTO, name="Toronto C", grants=0):
    """One return: ``cost`` is what running it cost, to which depreciation and interest are added."""
    return f"""INSERT INTO raw.ontario_municipal_transit
        (year, municipality_id, municipality, fares_and_fees, interest, expenses, amortization, trips,
         ontario_operating_grants, canada_operating_grants, ontario_capital_grants, canada_capital_grants,
         gas_tax_operating, gas_tax_capital, gas_tax)
        VALUES ({year}, '{municipality}', '{name}', {fares}, 10, {cost} + 10 + 50, 50, {trips}, {grants}, {grants}, {grants},
                {grants}, 0, 0, 7)"""


def series(name, place, values, day="07-01"):
    rows = ", ".join(f"('{name}', '{place}', '{year}-{day}', {value}, 'x')" for year, value in values.items())
    return f"INSERT INTO core.reference_series (series, geography, period_date, value, source) VALUES {rows}"


def prices(values):
    """Twelve months of prices for each year, in the three places the site uses."""
    return [
        series("cpi", place, values, f"{month:02}-01")
        for place in ("Canada", "Ontario", "Toronto")
        for month in range(1, 13)
    ]


# Made by ingest/accountability.py; empty, a name stands for itself.
NAMES = """CREATE TABLE core.organization_names (level VARCHAR, published_name VARCHAR, name_key VARCHAR, organization_id VARCHAR,
    relation VARCHAR, note VARCHAR)"""
LOADED = "INSERT INTO core.load_log VALUES ('example', 'core.spending', 0, TIMESTAMP '2026-12-01')"


class Site:
    """A test database that is filled with SQL, then exported or queried."""

    def __init__(self, path, run_export):
        self.path, self.run_export = path, run_export

    def fill(self, *statements):
        con = connect(self.path)
        for statement in statements:
            con.execute(statement)
        con.close()

    def __call__(self, name, *statements):
        """One page, exported from what the statements put in."""
        self.fill(*statements)
        return self.run_export("--only", name)[1][name]


@pytest.fixture
def site(tmp_path, run_export):
    return Site(tmp_path / "test.duckdb", run_export)


# --- Empty databases --------------------------------------------------------------------


@pytest.mark.parametrize("name", ["transportation", "health"])
def test_a_page_without_data_has_nulls_and_no_figures(site, name):
    page = site(name)
    assert page["answer"] is None and page["stats"] == []
    blocks = {
        key: value
        for key, value in page.items()
        if key not in {"meta", "marked_years", "stats", "notes", "record_lists"}
    }
    assert all(value in (None, []) for value in blocks.values()), blocks


# --- The TTC ------------------------------------------------------------------------------


def test_who_pays_for_a_trip(site):
    page = site(
        "transportation",
        TRANSIT,
        transit(2019, 400, 240, 100),
        transit(2025, 600, 240, 80),
        *prices({2019: 100, 2025: 120}),
        LOADED,
    )
    lead = page["ttc_who_pays"]
    assert lead["unit"] == "cad_each"
    parts = {line["key"]: dict(map(tuple, line["points"])) for line in lead["series"]}
    assert parts == {
        "fares": {"2019-01-01": 2.4, "2025-01-01": 3.0},
        "rest": {"2019-01-01": 1.6, "2025-01-01": 4.5},
    }
    assert page["answer"] == (
        "Riders paid 40% of what a TTC trip cost to run in 2025, against 60% in 2019; the rest came to $4.50 a trip, up from $1.60"
    )
    # Cost up half, a quarter after inflation, with a fifth fewer riders: told apart, on one scale.
    assert page["ttc_cost_index"]["headline"] == (
        "Running the TTC cost 50% more in 2025 than in 2019, or 25% more after inflation; it carried 20% fewer trips"
    )
    dates = [
        [point[0] for point in page[key]["nominal"][0]["points"]]
        for key in ("ttc_cost_index", "ttc_trips_index")
    ]
    assert dates[0] == dates[1]
    constant = dict(map(tuple, page["ttc_net_cost"]["nominal"][1]["points"]))
    assert (constant["2019-01-01"], constant["2025-01-01"]) == (1.92, 4.5)


def test_running_and_building_are_paid_for_apart(site):
    page = site(
        "transportation",
        TRANSIT,
        transit(2025, 600, 240, 80, grants=20),
        series("population", "Toronto (city)", {2025: 10}),
        LOADED,
    )
    running, building = page["ttc_running_funding"], page["ttc_building_funding"]
    assert {line["key"]: line["points"][0][1] for line in running["nominal"]} == {
        "toronto": 32,  # 600 less fares of 240 and two grants of 20, for ten people
        "ontario": 2,
        "federal": 2,
    }
    assert {line["key"] for line in building["nominal"]} == {"ontario", "federal"}
    assert "not in the return" in building["headline"]


def test_other_services_are_compared_only_when_their_return_can_be_right(site):
    page = site(
        "transportation",
        TRANSIT,
        transit(2024, 9e6, 3e6, 2e6, "1", "Hamiltown C"),
        transit(2025, 6e6, 2e6, 1e6),
        transit(2025, 4e6, 2e6, 2e6, "2", "Lowcost C"),
        transit(2025, 9e6, 3e6, 1e6, "3", "Dearville T"),
        transit(2025, 1e6, 3e6, 1e6, "4", "Oddfares R"),
        transit(2025, 900, 100, 50, "5", "Small Tp"),
        LOADED,
    )
    block = page["transit_compared"]
    assert [(row["label"], row["value"], row["level"]) for row in block["rows"]] == [
        ("Lowcost", 1.0, None),
        ("Toronto", 4.0, "toronto"),
        ("Dearville", 6.0, None),
    ]
    assert "2nd lowest of 3 Ontario services" in block["headline"]
    left_out = next(note["text"] for note in page["notes"] if note["title"] == "Left out")
    assert "Hamiltown (its return for the year is not in yet" in left_out
    assert "Oddfares Region (its return gives fares above its whole cost)" in left_out
    assert "Small" not in left_out


def test_place_names():
    assert [place_name(text) for text in ("York R", "Simcoe Co", "St Catharines C", "Brant County")] == [
        "York Region",
        "Simcoe County",
        "St Catharines",
        "Brant County",
    ]


def budget(year, amount, line="Conventional"):
    return f"""INSERT INTO core.spending (level, source, fiscal_year, period_start, period_end, grain, organization, measure, amount)
        VALUES ('toronto', 'toronto.operating_budget', '{year}', '{year}-01-01', '{year}-12-31', 'year',
                'Toronto Transit Commission - {line}', 'budget', {amount})"""


def test_budget_changes_leave_unknown_years_blank(site):
    page = site(
        "transportation",
        TRANSIT,
        transit(2024, 500, 200, 100),
        transit(2025, 600, 240, 80),
        budget(2024, 90),
        budget(2024, 10, "Wheel Trans"),
        budget(2025, 110),
        budget(2026, 121),
        *prices({2024: 100, 2025: 102, 2026: 104}),
        LOADED,
    )
    newest, before, first = page["ttc_budget_changes"]["rows"]
    assert (newest["year"], newest["budget"], newest["budget_change"]) == ("2026", 121, 0.1)
    # The year is not over, and its return is not in.
    assert newest["prices_change"] is newest["trips_change"] is newest["cost_change"] is None
    assert (
        before["budget_change"],
        before["prices_change"],
        before["trips_change"],
        before["cost_change"],
    ) == (
        0.1,
        0.02,
        -0.2,
        0.2,
    )
    assert first["budget"] == 100 and first["budget_change"] is None
    # The budget and the return count differently: only words set them side by side.
    assert {ref["basis"]["label"] for ref in page["ttc_budget"]["sources"] if ref["basis"]} == {
        "the approved operating budget"
    }


def test_pay_list_joins_the_names_of_the_ttc_and_names_no_one(site):
    page = site(
        "transportation",
        """INSERT INTO core.public_salaries (level, source, year, employer, last_name, first_name, salary) VALUES
            ('ontario', 'ontario.public_salaries', 1996, 'Toronto Transit Commission', 'Someone', 'A', 120000),
            ('ontario', 'ontario.public_salaries', 2006, 'City of Toronto - TTC', 'Someone', 'B', 120000),
            ('ontario', 'ontario.public_salaries', 2019, 'City Of Toronto - Toronto Transit Commission', 'Someone', 'C', 120000),
            ('ontario', 'ontario.public_salaries', 2025, 'City of Toronto - Toronto Transit Comm.', 'Someone', 'D', 120000),
            ('ontario', 'ontario.public_salaries', 2025, 'City of Toronto - Toronto Transit Comm.', 'Someone', 'E', 260000),
            ('ontario', 'ontario.public_salaries', 2025, 'City of Toronto', 'Someone', 'F', 260000)""",
        *prices({1996: 50, 2006: 60, 2019: 80, 2025: 100}),
        LOADED,
    )
    listed, indexed = (dict(map(tuple, line["points"])) for line in page["ttc_pay"]["nominal"])
    assert (listed["1996-01-01"], listed["2006-01-01"], listed["2025-01-01"]) == (1, 1, 2)
    assert listed["2007-01-01"] is None  # a gap, not a zero
    assert indexed["2025-01-01"] == 1
    assert "Someone" not in json.dumps(page)


def test_contracts_that_name_the_ttc_are_not_the_ttcs_own(site):
    page = site(
        "transportation",
        """INSERT INTO core.contracts (level, source, organization, vendor, description, contract_date, value, procurement_method) VALUES
            ('toronto', 'toronto.awarded_contracts', 'Engineering', 'Paver', 'Watermain and TTC  track work', '2025-05-01', 5, 'competitive'),
            ('toronto', 'toronto.awarded_contracts', 'Parks', 'Mower', 'Mowing by the attcher', '2025-05-01', 5, 'competitive')""",
        LOADED,
    )
    assert [row["description"] for row in page["ttc_contracts"]["rows"]] == ["Watermain and TTC track work"]
    note = next(note for note in page["notes"] if note["about"] == "ttc_contracts")
    assert "Of the 2 City bodies on the City’s two contract lists, it has none" in note["text"]


# --- Signals: one case that raises each, and one just under the threshold ---------------------


def raised(site, signal_id):
    db = Database(site.path)
    db.setup("organization_of")
    signal = next(signal for signal in SIGNALS if signal.id == signal_id)
    return {row["year_start"].year: row for row in signal_rows(db, signal)}


def test_signal_fares_below_their_own_past(site):
    margin = SIGNAL_RULES["fare_share_fall"] * 1000
    many = MIN_TRIPS
    site.fill(
        NAMES,
        TRANSIT,
        *(transit(year, 1000, 600, many) for year in range(2015, 2020)),  # fares pay 60%
        transit(2024, 1000, 600 - margin + 1, many),
        transit(2025, 1000, 600 - margin - 1, many),
    )
    found = raised(site, "fares_below_past")
    assert list(found) == [2025]
    assert found[2025]["metric"] == pytest.approx(SIGNAL_RULES["fare_share_fall"] + 0.001)
    assert found[2025]["amount"] == pytest.approx(margin + 1)


def test_a_service_with_few_years_before_the_pandemic_has_no_past_to_fall_below(site):
    site.fill(
        NAMES,
        TRANSIT,
        *(transit(year, 1000, 600, MIN_TRIPS) for year in (2018, 2019)),
        transit(2025, 1000, 100, MIN_TRIPS),
    )
    assert raised(site, "fares_below_past") == {}


def peers(year, ours):
    """Four services at $1 to $4 a trip beyond fares, and Toronto at ``ours``. The highest quarter begins at $4 or at ours."""
    others = [
        transit(year, (n + 1) * MIN_TRIPS, MIN_TRIPS, MIN_TRIPS, str(n), f"Town {n} T") for n in range(1, 5)
    ]
    small = transit(year, 90 * MIN_TRIPS, 0, MIN_TRIPS - 1, "9", "Small Tp")
    return [*others, small, transit(year, (ours + 1) * MIN_TRIPS, MIN_TRIPS, MIN_TRIPS)]


def test_signal_trips_above_their_peers(site):
    site.fill(NAMES, TRANSIT, *peers(2024, 4), *peers(2025, 4.5))
    found = raised(site, "trips_above_peers")
    assert list(found) == [2025]  # in 2024 it shares the highest cost, where the quarter begins
    assert found[2025]["metric"] == pytest.approx(0.5)  # $4.50 against $3
    assert found[2025]["amount"] == pytest.approx(1.5 * MIN_TRIPS)


def test_both_tests_are_shown_for_each_service(site):
    past = [transit(year, 1000, 600, MIN_TRIPS) for year in range(2015, 2020)]
    page = site("transportation", NAMES, TRANSIT, *past, *peers(2025, 0.5), LOADED)
    rows = {row["municipality"]: row for row in page["transit_tests"]["rows"]}
    assert list(rows) == ["Toronto", "Town 1", "Town 2", "Town 3", "Town 4"]
    toronto = rows["Toronto"]
    assert (toronto["fare_share"], toronto["fare_share_before"], toronto["below_past"]) == (
        0.6667,
        0.6,
        False,
    )
    assert (rows["Town 4"]["above_peers"], rows["Town 3"]["above_peers"], rows["Town 4"]["below_past"]) == (
        True,
        False,
        None,
    )
    assert (
        "Fares paid 67% of the TTC’s running cost in 2025, against 60% on average"
        in page["ttc_against_past"]["headline"]
    )
    notes = {note["title"]: note["text"] for note in page["notes"]}
    assert (
        "0 of 4 changes" in notes["How unusual the fall is"]
        and "0 of 1 services" in notes["How unusual the fall is"]
    )
    assert notes["Where the line is"].endswith("The signal is raised above that: Town 4.")


def test_transit_signals_say_why_in_ordinary_words():
    found = [signal for signal in SIGNALS if signal.id in {"fares_below_past", "trips_above_peers"}]
    assert len(found) == 2
    for signal in found:
        assert "waste" not in f"{signal.label} {signal.measure} {signal.rule}".lower()
        assert signal.ordinary_reason and "Tested: every Ontario transit service" in signal.rule


# --- Other transport -----------------------------------------------------------------------------


def test_each_governments_transport_money_leaves_out_what_its_count_does(site):
    page = site(
        "transportation",
        """INSERT INTO core.spending (level, source, period_start, period_end, grain, organization, category, sector, measure, amount) VALUES
            ('toronto', 'legislatures.fir_toronto', '2025-01-01', '2025-12-31', 'year', 'Transit - conventional', 'Salaries',
             'Transportation and infrastructure', 'actual', 70),
            ('toronto', 'legislatures.fir_toronto', '2025-01-01', '2025-12-31', 'year', 'Transit - conventional', 'Amortization',
             'Transportation and infrastructure', 'actual', 500),
            ('toronto', 'legislatures.fir_toronto', '2025-01-01', '2025-12-31', 'year', 'Roads', 'Salaries',
             'Transportation and infrastructure', 'actual', 30)""",
        LOADED,
    )
    (block,) = page["organizations"]
    assert block["level"] == "toronto"
    assert [row["value"] for row in block["rows"]] == [70, 30]
    assert block["wholes"][0]["amount"] == 100
    assert "made up 70% of City of Toronto spending" in block["headline"]


# --- Audit reports -----------------------------------------------------------------------------------


def test_audit_reports_are_listed_and_marked_unread(site, raw_dir, tmp_path):
    folder = raw_dir / "reports" / "toronto_auditor_general"
    folder.mkdir(parents=True)
    logs = raw_dir / "_pulls"
    logs.mkdir()
    records = [
        ("a.pdf", "Audit of Toronto Transit Commission Buses", "Letter from the Chair", "May 1, 2025"),
        ("b.pdf", "Audit of Toronto Transit Commission Buses", "Read The Full Report", "May 1, 2025"),
        ("c.pdf", "Audit of Parks", "Read The Full Report", "May 1, 2025"),
        ("gone.pdf", "TTC report no longer saved", "Read The Full Report", "May 1, 2025"),
    ]
    lines = []
    for name, title, link, day in records:
        if name != "gone.pdf":
            (folder / name).write_bytes(b"%PDF")
        url = f"https://example.org/{name}"
        lines.append(
            {
                "source": "reports",
                "subdir": "toronto_auditor_general",
                "url": url,
                "title": title,
                "link_text": link,
                "date": day,
                "filename": name,
            }
        )
    (logs / "reports-2026-01-01T00-00-00.jsonl").write_text("\n".join(map(json.dumps, lines)))
    con = connect(tmp_path / "test.duckdb")
    reports.load_auditor_reports(con)
    con.close()
    page = site("transportation", LOADED)
    assert page["ttc_audits"]["rows"] == [
        {
            "title": "Audit of Toronto Transit Commission Buses",
            "published": "2025-05-01",
            "url": "https://example.org/b.pdf",
            "is_read": False,
        }
    ]


# --- Health --------------------------------------------------------------------------------------------


def ministry(year, amount):
    return f"""INSERT INTO core.spending (level, source, period_start, period_end, grain, organization, sector, measure, amount)
        VALUES ('ontario', 'ontario.ministry_statements', '{year}-04-01', '{year + 1}-03-31', 'year', 'Health', 'Health', 'actual', {amount})"""


TRANSFERS = """CREATE TABLE raw.federal_transfers_by_province AS SELECT * FROM (VALUES
    ('2023-24', 'Ontario', 'Canada Health Transfer', 20.0::DECIMAL(18, 2)), ('2024-25', 'Ontario', 'Canada Health Transfer', 25.0),
    ('2024-25', 'Quebec', 'Canada Health Transfer', 99.0)) t(fiscal_year, province, transfer, amount)"""
PLANNED = """CREATE TABLE raw.federal_major_transfers AS SELECT * FROM (VALUES
    ('2024-25', 'Ontario', 'Canada Health Transfer', 24.0::DECIMAL(18, 2), false), ('2025-26', 'Ontario', 'Canada Health Transfer', 30.0, true))
    t(fiscal_year, province, transfer, amount, is_plan)"""


def test_the_transfer_paid_and_the_one_expected_are_two_lines(site):
    page = site("health", TRANSFERS, PLANNED, ministry(2023, 80), ministry(2024, 100), LOADED)
    lines = {line["key"]: line["points"] for line in page["transfer"]["nominal"]}
    assert lines == {
        "paid": [["2023-04-01", 20], ["2024-04-01", 25]],
        "expected": [["2025-04-01", 30]],  # the past year of the other table is not repeated
    }
    assert [point[1] for point in page["transfer_share"]["nominal"][0]["points"]] == [0.25, 0.25]
    note = next(note for note in page["notes"] if note["about"] == "transfer_share")
    assert "general revenue" in note["text"] and "1977" in note["text"]


def program(name, organization, budget, actual):
    rows = ", ".join(
        f"""('ontario', 'ontario.fao_spending', '2025-26', '{start}', '{end}', '{grain}', '{organization}', '{name}', 'Health', '{measure}', {amount})"""
        for start, end, grain, measure, amount in [
            ("2025-04-01", "2026-03-31", "year", "budget", budget),
            *(
                (start, end, "quarter", "actual", actual / 4)
                for start, end in [
                    ("2025-04-01", "2025-06-30"),
                    ("2025-07-01", "2025-09-30"),
                    ("2025-10-01", "2025-12-31"),
                    ("2026-01-01", "2026-03-31"),
                ]
            ),
        ]
    )
    return f"""INSERT INTO core.spending
        (level, source, fiscal_year, period_start, period_end, grain, organization, program, sector, measure, amount) VALUES {rows}"""


def test_the_entry_below_zero_is_set_apart(site):
    page = site(
        "health",
        program("Hospitals", "Ministry of Health", 100e6, 120e6),
        program("Drugs", "Ministry of Health", 50e6, 40e6),
        program("Other Programs", "Ministry of Long-Term Care", -60e6, -76e6),
        LOADED,
    )
    assert [row["label"] for row in page["program_spending"]["rows"]] == ["Hospitals", "Drugs"]
    assert "wholes" not in page["program_spending"]
    assert [row["label"] for row in page["programs_vs_plan"]["rows"]] == ["Hospitals", "Drugs"]
    note = next(note for note in page["notes"] if note["about"] == "program_spending")
    assert "−$76 million under “Other Programs” of the Ministry of Long-Term Care" in note["text"]
    # The list keeps it, with no percentage of a plan below zero.
    other = page["programs"]["rows"][-1]
    assert (other["actual"], other["variance"]) == (-76e6, None)


def hospital(name, year, amount):
    return f"""INSERT INTO core.payments (level, source, period_start, period_end, organization, program, payee, amount)
        VALUES ('ontario', 'ontario.payments', '{year}-04-01', '{year + 1}-03-31', 'Health', 'Operation of Hospitals', '{name}', {amount})"""


def test_hospitals_that_merged_have_no_change(site):
    page = site(
        "health",
        hospital("Lake Hospital", 2023, 100),
        hospital("Lake Hospital", 2024, 105),
        hospital("Old Name Hospital", 2023, 50),
        hospital("New Name Health", 2024, 60),
        *prices({2023: 100, 2024: 110, 2025: 110}),
        series("population", "Ontario", {2023: 10, 2024: 10}),
        LOADED,
    )
    table = page["hospitals"]
    assert table["years"] == ["2023-24", "2024-25"]
    rows = {row["hospital"]: row for row in table["rows"]}
    assert rows["Lake Hospital"]["amounts"] == [100, 105]
    assert rows["Lake Hospital"]["change"] == 0.05
    assert rows["Lake Hospital"]["real_change_per_person"] < 0  # prices rose more
    assert not rows["Lake Hospital"]["renamed"]
    for name, amounts in (("Old Name Hospital", [50, None]), ("New Name Health", [None, 60])):
        assert rows[name]["amounts"] == amounts and rows[name]["change"] is None and rows[name]["renamed"]
    assert table["headline"].startswith("1 of 1 hospital corporations got less operating money")


def city_line(line, service, *amounts):
    names = {
        "cost": "40X.L{}.C01.07",
        "worn": "40X.L{}.C01.16",
        "ontario": "12X.L{}.C01.01",
        "fees": "12X.L{}.C01.04",
    }
    return [
        f"('2025', 'slc.{names[key].format(line)}', '{service}', '{amount}', 'currency')"
        for key, amount in amounts
    ]


def test_city_health_grants_above_the_cost_leave_nothing_for_the_city(site):
    values = [
        *city_line(
            "1010", "Public health services", ("cost", 110), ("worn", 10), ("ontario", 60), ("fees", 15)
        ),
        *city_line("1035", "Ambulance dispatch", ("cost", 40), ("ontario", 45)),
    ]
    page = site(
        "health",
        "CREATE TABLE raw.fir_toronto AS SELECT * FROM (VALUES "
        + ", ".join(values)
        + ") t(marsyear, slc, schedule_line_desc, amount, datatype_desc)",
        LOADED,
    )
    first, second = page["city_funding"]["rows"]
    assert (first["service"], first["cost"], first["city"]) == ("Public health", 100, 25)
    assert first["from_ottawa"] is None
    assert (second["cost"], second["from_province"], second["city"]) == (40, 45, 0)
    assert any(note["title"] == "Grants above the cost" for note in page["notes"])


def test_ambulances_are_held_to_their_own_target(site):
    page = site(
        "health",
        """CREATE TABLE raw.ontario_ambulance_response AS SELECT * FROM (VALUES
            ('Toronto', 2022, 'CTAS 1', 8, 0.75, 0.80), ('Toronto', 2022, 'SCA', 6, 0.75, 0.70), ('Toronto', 2023, 'SCA', 6, 0.75, NULL),
            ('Elsewhere', 2022, 'SCA', 9, 0.30, 0.90)) t(area, year, severity, target_minutes, planned_share, actual_share)""",
        LOADED,
    )
    block = page["ambulances"]
    assert block["period_label"] == "2022"
    assert [(row["label"], row["value"]) for row in block["rows"]] == [
        ("Sudden cardiac arrest", 0.7),
        ("Level 1: needs resuscitation", 0.8),
    ]
    assert block["headline"].startswith(
        "Toronto's ambulances met their own target for 1 of 2 kinds of call in 2022"
    )
    assert all(ref["basis"] is None for ref in block["sources"])  # a result, not money


def test_older_people_are_counted_not_divided(site):
    page = site(
        "health",
        series("population_65_plus", "Ontario", {2015: 100, 2025: 150}),
        series("population_80_plus", "Ontario", {2015: 20, 2025: 25}),
        LOADED,
    )
    block = page["older_people"]
    assert block["unit"] == "count" and block["real_per_capita"] is None
    assert block["nominal"][0]["points"][0] == [date(2015, 1, 1).isoformat(), 100]
    assert "50% more than ten years before" in block["headline"]
