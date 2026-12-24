"""The export step, checked against the JSON Schemas made from the site's types."""

import json
import sys

import jsonschema
import pytest

import export.__main__ as exporter
from export.common import ROOT
from export.pages import PAGES
from ingest.common import connect


@pytest.fixture
def run_export(tmp_path, monkeypatch, capsys):
    """Run the export on a test database; returns its output and the pages by name."""
    out = tmp_path / "out"

    def run(*arguments):
        monkeypatch.setattr(
            sys, "argv", ["export", "--db", str(tmp_path / "test.duckdb"), "--out", str(out), *arguments]
        )
        code = exporter.main()
        captured = capsys.readouterr()
        assert code == 0, captured.err
        pages = {path.stem: json.loads(path.read_text(encoding="utf-8")) for path in out.glob("*.json")}
        return captured.out.splitlines(), pages

    return run


def load_schema(name):
    return json.loads((ROOT / "web" / "schema" / f"{name}.schema.json").read_text(encoding="utf-8"))


def check_schema(name, page):
    jsonschema.validate(page, load_schema(name))


def nullable_sections(name):
    """Sections of a page that may be null, which the site shows as "data not loaded yet"."""
    schema = load_schema(name)
    page = schema["definitions"][schema["$ref"].rsplit("/", 1)[1]]
    return {key for key, value in page["properties"].items() if {"type": "null"} in value.get("anyOf", [])}


def test_empty_database_exports_every_page(tmp_path, run_export):
    connect(tmp_path / "test.duckdb").close()

    lines, pages = run_export()
    assert set(pages) == set(PAGES)
    assert all(line.startswith("written") for line in lines)
    for name, page in pages.items():
        check_schema(name, page)
        assert page["meta"] == {
            "schema_version": 1,
            "generated_at": "1970-01-01T00:00:00Z",
            "is_sample": False,
        }
        assert page.get("stats", []) == []
        # Comes from ACCESS_LOG.md, not from the database.
        sections = nullable_sections(name) - {"unavailable"}
        assert {key: page[key] for key in sections} == dict.fromkeys(sections), name

    lines, again = run_export()
    assert len(lines) == len(PAGES)
    assert all(line.startswith("unchanged") for line in lines)
    assert again == pages


def test_infrastructure_page(tmp_path, run_export):
    con = connect(tmp_path / "test.duckdb")
    con.execute("""
        INSERT INTO core.infrastructure_projects
            (level, source, project_id, title, latitude, longitude, end_date, total_cost, source_file) VALUES
        ('ontario', 'ontario.ontario_builds', '1', 'Small bridge', 43.7, -79.4, '2027-12-31', 1000000.4, 'b_20260115.csv'),
        ('ontario', 'ontario.ontario_builds', '2', NULL, 0, 0, NULL, 2500000, 'b_20260115.csv')
    """)
    con.close()

    _, pages = run_export("--only", "infrastructure")
    assert set(pages) == {"infrastructure"}
    page = pages["infrastructure"]
    check_schema("infrastructure", page)

    assert [(stat["key"], stat["value"]) for stat in page["stats"]] == [("ontario_projects", 2)]
    projects = page["projects"]
    assert projects["total_rows"] == 2
    costliest, bridge = projects["rows"]
    assert (costliest["title"], costliest["total_cost"]) == ("Untitled project", 2500000)
    assert (costliest["latitude"], costliest["longitude"]) == (None, None)  # 0, 0 is not in Canada
    assert (bridge["total_cost"], bridge["end_date"]) == (1000000, "2027-12-31")
    assert (bridge["latitude"], bridge["longitude"]) == (43.7, -79.4)
    assert projects["sources"][0]["as_of"] == "2026-01-15"  # from the file name
    assert page["ward_capital"] is None


def test_file_is_rewritten_only_when_figures_change(tmp_path):
    path = tmp_path / "page.json"
    page = {"meta": {"generated_at": "2026-01-01T00:00:00Z"}, "stats": [1]}
    assert exporter.write_if_changed(path, page)[0] == "written"
    before = path.read_bytes()

    later = {**page, "meta": {"generated_at": "2026-02-02T00:00:00Z"}}
    assert exporter.write_if_changed(path, later)[0] == "unchanged"
    assert path.read_bytes() == before
    assert exporter.write_if_changed(path, {**later, "stats": [2]})[0] == "written"

    path.write_text("not json", encoding="utf-8")
    assert exporter.write_if_changed(path, page)[0] == "written"
    assert path.read_bytes() == before


def test_unknown_page_is_rejected(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["export", "--only", "contracts,nonsense"])
    with pytest.raises(SystemExit) as stopped:
        exporter.main()
    assert stopped.value.code == 2
    assert "unknown page: nonsense" in capsys.readouterr().err


def test_party_agreement_in_ontario_scorecards(tmp_path, run_export):
    con = connect(tmp_path / "test.duckdb")
    con.execute("""
        INSERT INTO core.votes (level, source, vote_id, body, session, vote_date, subject) VALUES
        ('ontario', 'x', '44-1/1', 'Legislative Assembly', '44-1', '2025-05-05', 'First'),
        ('ontario', 'x', '44-1/2', 'Legislative Assembly', '44-1', '2025-05-06', 'Second')
    """)
    con.execute("""
        INSERT INTO core.vote_ballots (level, source, vote_id, person_name, party, district, ballot) VALUES
        ('ontario', 'x', '44-1/1', 'Ann', 'Liberal', 'A', 'yes'),
        ('ontario', 'x', '44-1/1', 'Bob', 'Liberal', 'B', 'yes'),
        ('ontario', 'x', '44-1/1', 'Cal', 'Liberal', 'C', 'no'),
        ('ontario', 'x', '44-1/1', 'Dee', 'Liberal', 'D', 'yes'),
        ('ontario', 'x', '44-1/1', 'Eve', 'Green', 'E', 'yes'),
        ('ontario', 'x', '44-1/1', 'Flo', 'Green', 'F', 'yes'),
        ('ontario', 'x', '44-1/2', 'Ann', 'Liberal', 'A', 'no'),
        ('ontario', 'x', '44-1/2', 'Bob', 'Liberal', 'B', 'no'),
        ('ontario', 'x', '44-1/2', 'Cal', 'Liberal', 'C', 'no'),
        ('ontario', 'x', '44-1/2', 'Dee', 'Independent', 'D', 'yes')
    """)
    con.close()

    _, pages = run_export("--only", "politicians")
    check_schema("politicians", pages["politicians"])
    found = {
        row["name"]: (row["party"], row["party_agreement"])
        for row in pages["politicians"]["scorecards"]["rows"]
    }
    assert found == {
        "Ann": ("Liberal", 1.0),
        "Bob": ("Liberal", 1.0),
        "Cal": ("Liberal", 0.5),
        "Dee": ("Independent", 1.0),  # judged only on the vote cast as a Liberal
        "Eve": ("Green", None),  # two members can only agree or tie
        "Flo": ("Green", None),
    }
