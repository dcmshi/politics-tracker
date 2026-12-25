"""Data whose publisher has not agreed to its reuse is loaded apart and never published."""

import csv
import json
import re
from datetime import date
from pathlib import Path

import pytest

import inventory
from analysis import settings
from export import held as gate
from export.common import Database
from export.held import Guarded, HeldDataError, about_held, held_sources, unsettled
from export.sources import CONSENT_NEEDED, LICENCES, SOURCES, ConsentNeeded
from ingest import common, transit_reports, wait_times
from ingest.__main__ import fingerprint
from tracker_scrapers import held
from tracker_scrapers.base import load_sources

ROOT = Path(__file__).parents[1]
STATIC = ROOT / "web" / "static"
CONSENT = {
    "publisher": "Example Agency",
    "datasets": ["reports/example"],
    "date": date(2027, 1, 31),
    "given_by": "Licensing office",
    "record": "https://example.org/letter",
    "covers": "Totals",
}
# Made-up, and in no other data: finding it in a published file means that held data got out.
CANARY = "Zzyzx"


# --- What is held --------------------------------------------------------------------------------


def example(mark):
    return {"reports": {"sites": [{"name": "example", **({} if mark is None else {"held": mark})}]}}


@pytest.mark.parametrize(
    ("mark", "consents", "is_held"),
    [
        (True, [], True),
        (True, [CONSENT], True),  # the consent alone publishes nothing
        (False, [], True),  # nor does the switch
        (False, [CONSENT], False),
        (None, [], False),  # never held
    ],
)
def test_publishing_takes_the_switch_and_a_consent_on_record(mark, consents, is_held):
    assert held.held_in(example(mark), consents) == ({"reports/example"} if is_held else set())


def test_a_mark_on_a_spider_covers_all_its_datasets():
    assert held.held_in({"everything": {"held": True, "datasets": [{"name": "a"}]}}, []) == {"everything"}
    assert held.is_held("elections_ontario", "CS")
    assert not held.is_held("reports", "pbo")


@pytest.mark.parametrize("field", ["date", "given_by", "record", "datasets"])
def test_a_consent_says_when_who_and_where(field):
    with pytest.raises(ValueError, match=field):
        held.checked([{**CONSENT, field: None}])


def test_every_held_dataset_is_described_and_the_other_way_round():
    assert unsettled() == []
    for entry in CONSENT_NEEDED:
        assert LICENCES[entry.licence].url and set(entry.sources) <= set(SOURCES)
    needed = [ConsentNeeded("Example Agency", "ontario", "Reports", "Consent", "", ("reports/example",))]
    assert "no consent is on record" in unsettled(needed, set(), [])[0]
    assert unsettled(needed, set(), [CONSENT]) == unsettled(needed, {"reports/example"}, []) == []
    assert unsettled([], {"reports/other"}, []) == ["reports/other is held, but not in CONSENT_NEEDED"]


def test_no_publisher_is_released_without_its_consent():
    agreed = {dataset for consent in held.consents() for dataset in consent["datasets"]}
    for entry in CONSENT_NEEDED:
        assert gate.entry_is_held(entry) or set(entry.datasets) <= agreed, entry.publisher


# --- Loading -------------------------------------------------------------------------------------


@pytest.fixture
def released(monkeypatch):
    """A switch that makes one dataset held or not, for every module that asks."""

    def set_to(is_held):
        monkeypatch.setattr(common, "is_held", lambda *_: is_held)

    return set_to


def donation(name):
    return (
        f"SELECT 'ontario' AS level, 'party' AS recipient_type, '{name}' AS recipient, 2025 AS year, "
        "'unknown' AS donor_class, 5 AS amount, 'filed' AS return_status, false AS counted_elsewhere"
    )


def test_data_moves_when_its_mark_changes(con, rows, released):
    def load():
        place = common.shelf(con, "x.y", "example", raw=["example_rows"], core=["donations"])
        con.execute(f"CREATE OR REPLACE TABLE {place.raw}.example_rows AS SELECT 1 AS n")
        common.replace_source(con, f"{place.core}.donations", "x.y", donation("Party"))

    def places():
        tables = "SELECT schema_name FROM duckdb_tables() WHERE table_name = 'example_rows'"
        return {
            "raw": [row["schema_name"] for row in rows(con, tables)],
            "core": rows(con, "SELECT count(*) AS n FROM core.donations WHERE source = 'x.y'")[0]["n"],
            "held": rows(con, "SELECT count(*) AS n FROM held.donations WHERE source = 'x.y'")[0]["n"],
            "logs": [rows(con, f"SELECT count(*) AS n FROM {s}.load_log")[0]["n"] for s in ("core", "held")],
        }

    common.replace_source(con, "core.donations", "other", donation("Other"))  # not this source's
    con.execute("DELETE FROM core.load_log")
    for _ in range(2):
        released(True)
        load()
        assert places() == {"raw": ["held"], "core": 0, "held": 1, "logs": [0, 1]}
        released(False)
        load()
        assert places() == {"raw": ["raw"], "core": 1, "held": 0, "logs": [1, 0]}
    assert rows(con, "SELECT count(*) AS n FROM core.donations WHERE source = 'other'") == [{"n": 1}]


def test_a_loader_runs_again_when_its_data_is_released(raw_dir, monkeypatch):
    module, inputs = Path(common.__file__), [("example", "a")]
    before = fingerprint(module, inputs)
    monkeypatch.setattr("ingest.__main__.is_held", lambda *_: True)
    assert fingerprint(module, inputs) != before


STATISTICS = "operating-statistics---2025"


def test_ttc_statistics_keep_the_year_of_the_page_and_of_the_column(con, add_raw, rows):
    folder = ("reports", transit_reports.SITE)
    add_raw("ttc_statistics.html", *folder, f"{STATISTICS}--Conventional-System.html")
    add_raw("ttc_statistics.html", *folder, f"{STATISTICS}--Governance.html")  # not a table of these
    transit_reports.load_ttc_operating_statistics(con)
    found = rows(con, f"SELECT * FROM held.{transit_reports.TABLE} ORDER BY table_name DESC, item, year DESC")
    assert {(row["page_year"], row["service"]) for row in found} == {(2025, "conventional")}
    assert [(row["table_name"], row["item"], row["year"], row["value"]) for row in found] == [
        ("Trips", "Total", 2025, 1234000),
        ("Trips", "Total", 2024, 1200500),
        ("Subway Cars", "Cars", 2025, 10.5),  # a dash or an empty cell is no number
        ("Passengers by Vehicle Mode", "Buses", 2025, 800000),
    ]


def test_emergency_waits_of_ontario_by_month_and_of_each_hospital(con, add_raw, rows):
    path = add_raw("emergency_waits.html", "reports", wait_times.SITE, "waits.html")
    wait_times.load_emergency(con)
    found = rows(con, f"SELECT * FROM held.{wait_times.TABLE} WHERE patients = '{wait_times.ALL}'")
    assert [(row["month"], row["place"], row["value"]) for row in found] == [
        (date(2025, 1, 1), "Ontario", 2.0),
        (date(2025, 2, 1), "Ontario", 1.5),
        (date(2025, 2, 1), "Sample Hospital", 0.5),
        (date(2025, 2, 1), "Other Sample Hospital", 3.2),
    ]
    admitted = rows(con, f"SELECT measure, value FROM held.{wait_times.TABLE} WHERE patients = 'admitted'")
    assert [tuple(row.values()) for row in admitted] == [
        ("average hours in the department", 20.5),
        ("share within the target of 8 hours", 0.25),
    ]
    page = path.read_text(encoding="utf-8")
    with pytest.raises(ValueError, match="same month"):
        list(wait_times.waits(page.replace("<td>202502</td><td>1.5", "<td>202502</td><td>1.6")))


# --- The gate ------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "query",
    [
        "SELECT * FROM held.donations",
        "SELECT * FROM core.donations JOIN HELD . donations USING (year)",
        'SELECT * FROM "held"."donations"',
        "CREATE TEMP TABLE x AS SELECT * FROM held.donations",
        "SET search_path = 'core,held'",
        "USE held",
    ],
)
def test_no_query_can_read_held_data(con, query):
    con.execute("CREATE TABLE held.donations (year INTEGER)")
    with pytest.raises(HeldDataError):
        Guarded(con).execute(query)


def test_other_uses_of_the_word_are_no_reading(con):
    assert Guarded(con).execute(
        "-- Votes held. See held.donations\nWITH held AS (SELECT 1 AS h) SELECT h FROM held h"
    ).fetchall() == [(1,)]


def test_no_query_of_the_export_names_held_data():
    for path in sorted((ROOT / "export").rglob("*")):
        if path.suffix in {".sql", ".py"} and path.name != "held.py":
            text = path.read_text(encoding="utf-8")
            code = gate.COMMENTS.sub(" ", text) if path.suffix == ".sql" else text
            assert not re.search(r"(?i)\b(from|join)\s+\"?held\"?\.", code), path


@pytest.fixture
def database(con, tmp_path):
    """The export's view of the test database, once ``con`` is done with it."""

    def open_it():
        con.close()
        return Database(tmp_path / "test.duckdb")

    return open_it


def test_a_held_source_cannot_be_cited_or_seen(con, database):
    con.execute("CREATE TABLE held.donations (year INTEGER); INSERT INTO held.donations VALUES (1)")
    db = database()
    assert not db.has("held.donations")
    with pytest.raises(HeldDataError, match=r"donations\.elections_ontario"):
        db.ref("donations.elections_ontario")


def test_the_export_stops_if_held_data_is_in_the_published_tables(con, database):
    common.replace_source(con, "core.donations", "donations.elections_ontario", donation("Party"))
    with pytest.raises(SystemExit, match="Nothing was exported"):
        database()


def test_nothing_held_reaches_any_exported_file(con, tmp_path, run_export):
    """Every page and every file for programs, with held tables full of names found nowhere else."""
    place = common.shelf(
        con,
        "donations.elections_ontario",
        "elections_ontario",
        raw=["ontario_contributions"],
        core=["donations", "contracts", "spending"],
    )
    assert place.core == "held"
    con.execute(f"CREATE TABLE held.ontario_contributions AS SELECT '{CANARY}, Jan' AS contributor")
    con.execute(f"CREATE TABLE held.{wait_times.TABLE} AS SELECT '{CANARY} Hospital' AS place, 7.77 AS value")
    common.replace_source(
        con, "held.donations", "donations.elections_ontario", donation(f"{CANARY} Party of Ontario")
    )
    con.execute(f"""
        INSERT INTO held.contracts (level, source, vendor, value, contract_date)
        VALUES ('toronto', 'x', '{CANARY} Transit Ltd', 777777777, '2025-05-05')
    """)
    con.close()

    run_export()
    files = [path for path in (tmp_path / "out").rglob("*") if path.is_file()]
    assert {"index.json", "llms.txt", "llms-full.txt", "about.md", "sitemap.xml"} <= {p.name for p in files}
    for path in files:
        text = path.read_text(encoding="utf-8")
        assert CANARY not in text and "777777777" not in text, path
    about = json.loads((tmp_path / "out" / "data" / "about.json").read_text(encoding="utf-8"))
    assert about["held"] == about_held() and about["sources"] is None
    # A list of names: no figure has a place in it.
    assert {type(value) for row in about["held"] or [] for value in row.values()} <= {str}


def test_no_committed_file_names_a_held_source():
    names = {SOURCES[source]["name"] for source in held_sources()} | {f'"{s}"' for s in held_sources()}
    # "(?!)" matches nothing, for the day when every publisher has agreed.
    pattern = re.compile("|".join(map(re.escape, sorted(names))) or "(?!)")
    for path in sorted(STATIC.rglob("*")):
        if path.suffix in {".json", ".md", ".txt", ".xml"}:
            found = pattern.search(path.read_text(encoding="utf-8"))
            assert not found, f"{path} names {found and found[0]}"


# --- Outside the database ------------------------------------------------------------------------


def test_held_documents_are_off_by_default_and_marked():
    families = settings.load().families.values()
    found = [family for family in families if family.held]
    assert found and not any(family.default for family in found)
    folders = {f"{family.folder}" for family in families}
    documents = {
        f"reports/{site['name']}"
        for site in load_sources()["reports"]["sites"]
        if site.get("held") and ".pdf" in str(site.get("files", "")).replace("\\", "")
    }
    assert documents <= folders  # so that whoever adds one also decides that no model reads it


def test_the_inventory_lists_held_files_apart(tmp_path, monkeypatch):
    raw = tmp_path / "raw"
    for name in ("elections_ontario/CS/a.zip", "pbo/publications/b.pdf"):
        (raw / name).parent.mkdir(parents=True)
        (raw / name).write_bytes(b"x")
    for name, value in {"RAW": raw, "OUT": tmp_path / "out", "CACHE": raw / "_state" / "c.json"}.items():
        monkeypatch.setattr(inventory, name, value)
    inventory.main()

    def table(name):
        with open(tmp_path / "out" / name, encoding="utf-8", newline="") as handle:
            return list(csv.DictReader(handle))

    assert [row["file"] for row in table("files.csv")] == ["b.pdf"]
    assert [row["file"] for row in table("held.csv")] == ["a.zip"]
    assert [(row["spider"], row["held"]) for row in table("sources.csv")] == [
        ("elections_ontario", "yes"),
        ("pbo", ""),
    ]
