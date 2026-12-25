"""The export step, checked against the JSON Schemas made from the site's types."""

import sys

import pytest

import export.__main__ as exporter
from export.pages import LISTS, PAGES
from ingest.common import connect


def nullable_sections(schema):
    """Sections of a page that may be null, which the site shows as "data not loaded yet"."""
    page = schema["definitions"][schema["$ref"].rsplit("/", 1)[1]]
    return {key for key, value in page["properties"].items() if {"type": "null"} in value.get("anyOf", [])}


def test_empty_database_exports_every_page(tmp_path, run_export, schema_of):
    connect(tmp_path / "test.duckdb").close()

    lines, files = run_export()
    pages = {path: page for path, page in files.items() if "/" not in path}
    assert set(pages) == set(PAGES)
    assert {path.split("/")[0] for path in files if "/" in path} <= set(LISTS)
    assert all(line.startswith("written") for line in lines)
    for name, page in pages.items():
        assert page["meta"] == {
            "schema_version": 1,
            "generated_at": "1970-01-01T00:00:00Z",
            "is_sample": False,
        }
        assert page.get("stats", []) == []
        # These come from ACCESS_LOG.md and sources.yaml, not from the database.
        sections = nullable_sections(schema_of(name)) - {"unavailable", "missing", "held", "consents"}
        assert {key: page[key] for key in sections} == dict.fromkeys(sections), name

    lines, again = run_export()
    assert len(lines) == len(PAGES) + 1  # and the files for programs
    assert all(line.startswith("unchanged") for line in lines)
    assert again == files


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
        ('ontario', 'x', '44-1/1', 'Acting Speaker', NULL, NULL, 'yes'),
        ('ontario', 'x', '44-1/2', 'Ann', 'Liberal', 'A', 'no'),
        ('ontario', 'x', '44-1/2', 'Bob', 'Liberal', 'B', 'no'),
        ('ontario', 'x', '44-1/2', 'Cal', 'Liberal', 'C', 'no'),
        ('ontario', 'x', '44-1/2', 'Dee', 'Independent', 'D', 'yes')
    """)
    con.close()

    _, pages = run_export("--only", "politicians")
    found = {
        row["name"]: (row["party"], row["party_agreement"])
        for row in pages["politicians"]["scorecards"]["rows"]
    }
    # "Acting Speaker" is nobody in particular, so that ballot has no scorecard.
    assert found == {
        "Ann": ("Liberal", 1.0),
        "Bob": ("Liberal", 1.0),
        "Cal": ("Liberal", 0.5),
        "Dee": ("Independent", 1.0),  # judged only on the vote cast as a Liberal
        "Eve": ("Green", None),  # two members can only agree or tie
        "Flo": ("Green", None),
    }


def test_claim_without_an_end_date_is_counted(tmp_path, run_export):
    con = connect(tmp_path / "test.duckdb")
    con.execute("INSERT INTO core.load_log VALUES ('x', 'core.expenses', 3, TIMESTAMP '2026-01-01')")
    con.execute("""
        INSERT INTO core.expenses (level, source, role, organization, period_start, period_end, category, amount) VALUES
        ('federal', 'parliament.travel_expenses', 'official', 'Ports', '2025-05-01', '2025-05-03', 'travel', 100),
        ('federal', 'parliament.travel_expenses', 'official', 'Ports', '2025-05-01', NULL, 'travel', 20),
        ('federal', 'parliament.travel_expenses', 'official', 'Ports', '2026-05-01', NULL, 'travel', 3)
    """)
    con.close()
    _, pages = run_export("--only", "politicians")
    (row,) = pages["politicians"]["officials_expenses"]["rows"]
    assert (row["fiscal_year"], row["travel"], row["claims"]) == ("2025-26", 120, 2)
