"""The infrastructure page and its list files: one set of figures per government, never mixed."""

import importlib
import json

import jsonschema
import pytest

from export.common import ROOT
from ingest.common import connect

# The package also exports a function of this name.
module = importlib.import_module("export.pages.infrastructure")

# Ontario publishes locations; the federal list has more and costlier projects but none.
ONTARIO = """
    INSERT INTO core.infrastructure_projects
        (level, source, title, municipality, latitude, longitude, status, end_date, total_cost, source_file)
    VALUES
    ('ontario', 'ontario.ontario_builds', 'Small bridge', 'Toronto', 43.7, -79.4, 'Planning', '2027-12-31', 1000000.4, 'b_20260115.csv'),
    ('ontario', 'ontario.ontario_builds', NULL, NULL, 0, 0, NULL, NULL, 2500000, 'b_20260115.csv'),
    ('ontario', 'ontario.ontario_builds', 'New Buses (2023)', 'Barrie', 44.4, -79.7, 'Complete', NULL, NULL, 'b_20260115.csv')
"""
FEDERAL = """
    INSERT INTO core.infrastructure_projects
        (level, source, project_id, title, program, municipality, province, recipient, status, total_cost, government_contribution, source_file)
    SELECT 'federal', 'federal.infrastructure_projects', i::VARCHAR,
        CASE WHEN i < 2 THEN 'Metro' WHEN i = 2 THEN 'New buses, 2023' ELSE 'Project ' || i END,
        'Stream ' || i, CASE WHEN i = 2 THEN 'Orillia; Barrie' ELSE 'Laval' END, 'QC', 'City',
        CASE WHEN i % 2 = 0 THEN 'Complete' ELSE 'Planning' END, 9000000 - i // 2, 1000, 'list.csv'
    FROM range(0, 8) t(i)
"""
LOADED = "INSERT INTO core.load_log (source, core_table, loaded_at) VALUES ('federal.infrastructure_projects', 'core.infrastructure_projects', '2026-12-24 02:00:00')"


@pytest.fixture
def infrastructure(tmp_path, run_export):
    """Fill a database, export the page, check every file; returns (page, {level: its list})."""

    def check(name, content):
        schema = json.loads((ROOT / "web" / "schema" / f"{name}.schema.json").read_text(encoding="utf-8"))
        jsonschema.validate(content, schema)
        return content

    def build(*statements):
        con = connect(tmp_path / "test.duckdb")
        con.execute("DELETE FROM core.infrastructure_projects")
        for statement in statements:
            con.execute(statement)
        con.close()
        _, pages = run_export("--only", "infrastructure")
        assert set(pages) == {"infrastructure"}
        lists = {
            path.stem: check("infrastructure-list", json.loads(path.read_text(encoding="utf-8")))["projects"]
            for path in (tmp_path / "out" / "infrastructure").glob("*.json")
        }
        return check("infrastructure", pages["infrastructure"]), lists

    return build


def test_one_government(infrastructure):
    page, lists = infrastructure(ONTARIO)
    assert set(lists) == {"ontario"}
    assert lists["ontario"]["total_rows"] == 3
    costliest, bridge, buses = lists["ontario"]["rows"]
    assert (costliest["title"], costliest["total_cost"]) == ("Untitled project", 2500000)
    assert (bridge["total_cost"], bridge["end_date"]) == (1000000, "2027-12-31")
    assert buses["total_cost"] is None
    assert lists["ontario"]["sources"][0]["as_of"] == "2026-01-15"  # from the file name

    # 0, 0 is not in Canada, so that project is not on the map.
    assert [(p["title"], p["latitude"]) for p in page["project_map"]["rows"]] == [
        ("Small bridge", 43.7),
        ("New Buses (2023)", 44.4),
    ]
    [top] = page["top_projects"]
    assert [row["note"] for row in top["rows"]] == ["No published location, so not on the map", None]
    assert page["answer"] == top["headline"]
    assert page["answer"] == "The costliest Ontario project listed is Untitled project, at $2.5 million"
    assert [(s["key"], s["value"]) for s in page["stats"]] == [
        ("ontario_projects", 3),
        ("ontario_cost", 3500000),
    ]
    assert page["notes"] == []
    assert page["ward_capital"] is None


def test_a_government_without_locations(infrastructure):
    page, lists = infrastructure(FEDERAL, LOADED)
    assert set(lists) == {"federal"}
    assert page["project_map"]["rows"] == []  # loaded, but nothing to draw
    assert page["project_map"]["headline"] == "Projects with a published location: Federal, none"
    top = page["top_projects"][0]
    # Rows of the same name are told apart; "not on the map" would be said of every row.
    assert [row["note"] for row in top["rows"]] == ["Stream 0", "Stream 1", *[None] * 6]
    [source] = top["sources"]
    assert source["as_of"] == "2026-12-24"  # no date in the file name: the day it was loaded
    assert "eligible for federal money" in source["caveat"]
    assert "No status is published" in source["caveat"]


def test_limits_apply_to_each_government(infrastructure, monkeypatch):
    monkeypatch.setattr(module, "PROJECT_ROWS", 2)
    monkeypatch.setattr(module, "MAP_POINTS", 1)
    page, lists = infrastructure(FEDERAL, ONTARIO)
    assert [(level, len(lists[level]["rows"]), lists[level]["total_rows"]) for level in sorted(lists)] == [
        ("federal", 2, 8),
        ("ontario", 2, 3),
    ]
    assert [row["listed"] for row in page["project_totals"]["rows"]] == [2, 2]
    assert [p["title"] for p in page["project_map"]["rows"]] == ["Small bridge"]  # the costliest located


def test_the_map_is_shared_evenly_by_governments_with_locations(infrastructure, monkeypatch):
    monkeypatch.setattr(module, "MAP_POINTS", 2)
    located = (
        "UPDATE core.infrastructure_projects SET latitude = 45.5, longitude = -73.6 WHERE level = 'federal'"
    )
    page, _ = infrastructure(FEDERAL, located, ONTARIO)
    assert [p["level"] for p in page["project_map"]["rows"]] == ["federal", "ontario"]


def test_totals_match_the_lists(infrastructure):
    page, lists = infrastructure(FEDERAL, ONTARIO)
    rows = page["project_totals"]["rows"]
    assert [row["level"] for row in rows] == ["federal", "ontario"]
    assert [block["level"] for block in page["top_projects"]] == ["federal", "ontario"]
    for row in rows:
        listed = lists[row["level"]]["rows"]
        costs = [p["total_cost"] for p in listed if p["total_cost"] is not None]
        assert row["projects"] == row["listed"] == len(listed) == lists[row["level"]]["total_rows"]
        assert (row["with_cost"], row["total_cost"]) == (len(costs), sum(costs))
        assert row["complete"] == sum(p["status"] == "Complete" for p in listed)
        assert row["projects"] == sum(
            row[key] for key in ("complete", "under_construction", "planning", "other_status")
        )
        assert row["located"] == sum(p["level"] == row["level"] for p in page["project_map"]["rows"])
        assert row["located_share"] == pytest.approx(row["located"] / row["projects"], abs=1e-4)
    federal, ontario = rows
    assert (federal["government_contribution"], ontario["government_contribution"]) == (8000, None)


def test_overlap_is_stated_and_nothing_is_removed(infrastructure):
    page, _ = infrastructure(FEDERAL, ONTARIO)
    # "New Buses (2023)" in Barrie is "New buses, 2023" in Orillia and Barrie.
    assert [row["named_elsewhere"] for row in page["project_totals"]["rows"]] == [1, 1]
    [caution] = page["notes"]
    assert caution["about"] == "project_totals"
    assert "1 federal and 1 Ontario projects have the same name" in caution["text"]


def test_order_does_not_depend_on_the_order_loaded(infrastructure):
    ties = "UPDATE core.infrastructure_projects SET total_cost = 5, title = 'Same'"
    first = infrastructure(FEDERAL, ONTARIO, ties)
    again = infrastructure(
        FEDERAL.replace("range(0, 8) t(i)", "range(0, 8) t(i) ORDER BY i DESC"),
        ONTARIO,
        ties,
    )
    assert first == again


def test_list_of_a_government_no_longer_loaded_is_deleted(infrastructure):
    assert set(infrastructure(FEDERAL, ONTARIO)[1]) == {"federal", "ontario"}
    assert set(infrastructure(ONTARIO)[1]) == {"ontario"}
