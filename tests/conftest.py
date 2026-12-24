"""Fixtures shared by the tests. No test needs the downloaded data or the network."""

import json
import shutil
import sys
from pathlib import Path

import pytest

import export.__main__ as exporter
import ingest.__main__ as runner
from ingest import common, ontario, parliament

FIXTURES = Path(__file__).with_name("fixtures")


@pytest.fixture
def con(tmp_path):
    """A new database holding only the empty standard tables."""
    connection = common.connect(tmp_path / "test.duckdb")
    yield connection
    connection.close()


@pytest.fixture
def raw_dir(tmp_path, monkeypatch):
    """An empty stand-in for data/raw/, used by every module that reads it."""
    raw = tmp_path / "data" / "raw"
    raw.mkdir(parents=True)
    for module in (common, runner, ontario):
        monkeypatch.setattr(module, "RAW_DIR", raw)
    monkeypatch.setattr(parliament, "ROOT", tmp_path)
    return raw


@pytest.fixture
def add_raw(raw_dir):
    """Copy a file from tests/fixtures/ to where a spider would have saved it."""

    def add(fixture, *destination):
        path = raw_dir.joinpath(*destination)
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(FIXTURES / fixture, path)
        return path

    return add


@pytest.fixture
def rows():
    """Run a query and return its rows as dicts."""

    def run(connection, query):
        cursor = connection.execute(query)
        columns = [column[0] for column in cursor.description]
        return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]

    return run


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
