"""Fixtures shared by the tests. No test needs the downloaded data or the network."""

import json
import re
import shutil
import sys
from pathlib import Path

import jsonschema
import pytest

import export.__main__ as exporter
import ingest.__main__ as runner
from ingest import common, ontario, parliament

FIXTURES = Path(__file__).with_name("fixtures")
SCHEMAS = Path(__file__).parents[1] / "web" / "static" / "schema"


@pytest.fixture
def schema_of():
    return load_schema


def load_schema(path):
    """The schema of a data file, by its path without ".json": see web/scripts/validate-data.mjs."""
    for file in SCHEMAS.glob("*.schema.json"):
        parts = file.name.removesuffix(".schema.json").split(".")
        pattern = "/".join("[^/]+" if part == "any" else re.escape(part) for part in parts)
        if re.fullmatch(pattern, path):
            return json.loads(file.read_text(encoding="utf-8"))
    raise LookupError(f"No schema for {path}: is it in web/src/lib/data/types.ts?")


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
    """Run the export on a test database and check every file against its schema.

    Returns the output lines and {path under data/ without ".json": content}, lists and all.
    """
    out = tmp_path / "out"

    def run(*arguments):
        monkeypatch.setattr(
            sys, "argv", ["export", "--db", str(tmp_path / "test.duckdb"), "--out", str(out), *arguments]
        )
        code = exporter.main()
        captured = capsys.readouterr()
        assert code == 0, captured.err
        pages = {}
        for file in sorted((out / "data").rglob("*.json")):
            path = file.relative_to(out / "data").as_posix().removesuffix(".json")
            pages[path] = json.loads(file.read_text(encoding="utf-8"))
            jsonschema.validate(pages[path], load_schema(path))
        del pages["index"]  # the catalogue of the others: see test_access.py
        return captured.out.splitlines(), pages

    return run
