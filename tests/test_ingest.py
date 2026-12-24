"""The database schema, replace_source and the incremental runner."""

import os
import sys
from decimal import Decimal

import pytest

import ingest.__main__ as runner
from ingest import common

SPENDING = """SELECT 'federal' AS level, DATE '2024-04-01' AS period_start, DATE '2025-03-31' AS period_end,
                     'year' AS grain, 'actual' AS measure, unnest({amounts}) AS amount"""


def spending(con):
    return con.execute("SELECT source, amount FROM core.spending ORDER BY ALL").fetchall()


def test_connect_creates_the_tables_and_keeps_existing_rows(tmp_path):
    path = tmp_path / "new" / "folder" / "db.duckdb"
    con = common.connect(path)
    common.replace_source(con, "core.spending", "a", SPENDING.format(amounts=[1]))
    con.close()

    con = common.connect(path)
    tables = {
        name
        for (name,) in con.execute(
            "SELECT table_name FROM duckdb_tables() WHERE schema_name = 'core'"
        ).fetchall()
    }
    assert {"spending", "contracts", "grants", "expenses", "votes", "load_log", "load_state"} <= tables
    assert spending(con) == [("a", 1)]
    con.close()


def test_replace_source_replaces_only_its_own_rows(con):
    common.replace_source(con, "core.spending", "a", SPENDING.format(amounts=[1, 2]))
    common.replace_source(con, "core.spending", "b", SPENDING.format(amounts=[3]))
    count = common.replace_source(con, "core.spending", "a", SPENDING.format(amounts=[9]))

    assert count == 1
    assert spending(con) == [("a", 9), ("b", 3)]
    assert con.execute(
        "SELECT source, core_table, row_count FROM core.load_log ORDER BY loaded_at"
    ).fetchall() == [("a", "core.spending", 2), ("b", "core.spending", 1), ("a", "core.spending", 1)]


def test_replace_source_passes_parameters(con):
    query = SPENDING.format(amounts=[5]) + ", ? AS organization"
    common.replace_source(con, "core.spending", "a", query, ["Transport Canada"])
    assert con.execute("SELECT source, organization FROM core.spending").fetchall() == [
        ("a", "Transport Canada")
    ]


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (("'year' AS grain", "NULL AS grain"), "NOT NULL"),  # fails while inserting
        (("'year' AS grain", "no_such_column AS grain"), "no_such_column"),  # fails before inserting
    ],
)
def test_replace_source_rolls_back_on_error(con, change, message):
    common.replace_source(con, "core.spending", "a", SPENDING.format(amounts=[1]))
    # Both fail after the old rows were deleted.
    bad = SPENDING.format(amounts=[2]).replace(*change)
    with pytest.raises(Exception, match=message):
        common.replace_source(con, "core.spending", "a", bad)

    assert spending(con) == [("a", 1)]
    assert con.execute("SELECT count(*) FROM core.load_log").fetchone() == (1,)
    # The connection is usable again.
    common.replace_source(con, "core.spending", "a", SPENDING.format(amounts=[3]))
    assert spending(con) == [("a", 3)]


def test_raw_files_sorts_skips_bookkeeping_and_records_the_folder(raw_dir):
    folder = raw_dir / "spider" / "data"
    folder.mkdir(parents=True)
    for name in ("b.csv", "a.csv", "a.csv.meta.json", "c.txt"):
        (folder / name).touch()
    common.inputs_read.clear()
    assert [path.name for path in common.raw_files("spider", "data")] == ["a.csv", "b.csv", "c.txt"]
    assert [path.name for path in common.raw_files("spider", "data", "*.csv")] == ["a.csv", "b.csv"]
    assert common.inputs_read == {("spider", "data")}


def test_first_match():
    assert common.first_match(r"20\d\d", "budget-2023-2024.xlsx") == "2023"
    with pytest.raises(ValueError, match=r"budget\.xlsx"):
        common.first_match(r"20\d\d", "budget.xlsx")


def test_full_match():
    assert common.full_match(r"(\d+)-(\d+)", "44-1").groups() == ("44", "1")
    with pytest.raises(ValueError, match="45-1-x"):
        common.full_match(r"(\d+)-(\d+)", "45-1-x")


def test_connect_gives_an_older_database_new_columns_and_types(tmp_path):
    path = tmp_path / "old.duckdb"
    con = common.connect(path)
    con.execute("ALTER TABLE core.infrastructure_projects DROP COLUMN province")
    con.execute("ALTER TABLE core.infrastructure_projects ALTER total_cost SET DATA TYPE DOUBLE")
    con.execute("INSERT INTO core.infrastructure_projects (level, source, total_cost) VALUES ('a', 'b', 1.5)")
    con.close()
    con = common.connect(path)
    assert con.execute(
        "SELECT total_cost, typeof(total_cost), province FROM core.infrastructure_projects"
    ).fetchall() == [(Decimal("1.50"), "DECIMAL(18,2)", None)]
    con.close()


class FakeLoaders:
    """Two loaders and a way to run them as the command line does."""

    def __init__(self, folder, raw_dir, monkeypatch):
        self.ran = []
        self.db = folder / "runner.duckdb"
        self.code = folder / "fake_loader.py"
        self.code.write_text("version 1")
        self.input = raw_dir / "spider" / "watched" / "data.csv"
        self.input.parent.mkdir(parents=True)
        self.input.write_text("one")
        self.error = None
        self.monkeypatch = monkeypatch
        monkeypatch.setattr(
            runner,
            "collect",
            lambda: {
                "fake.watched": (self.watched, self.code),
                "other.unwatched": (self.unwatched, self.code),
            },
        )

    def watched(self, con):
        self.ran.append("watched")
        common.raw_files("spider", "watched")
        if self.error:
            raise self.error

    def unwatched(self, con):
        self.ran.append("unwatched")

    def run(self, *arguments):
        """Loaders that ran, and the exit code."""
        self.ran.clear()
        self.monkeypatch.setattr(sys, "argv", ["ingest", "--db", str(self.db), *arguments])
        code = runner.main()
        return list(self.ran), code


@pytest.fixture
def loaders(tmp_path, raw_dir, monkeypatch):
    return FakeLoaders(tmp_path, raw_dir, monkeypatch)


def test_unchanged_loader_is_skipped_but_one_without_inputs_always_runs(loaders):
    assert loaders.run() == (["watched", "unwatched"], 0)
    assert loaders.run() == (["unwatched"], 0)


def test_force_runs_unchanged_loaders(loaders):
    loaders.run()
    assert loaders.run("--force") == (["watched", "unwatched"], 0)


def test_only_selects_by_loader_or_module_name(loaders):
    assert loaders.run("--only", "fake.watched") == (["watched"], 0)
    assert loaders.run("--only", "other") == (["unwatched"], 0)


def test_loader_reruns_when_its_code_changes(loaders):
    loaders.run()
    loaders.code.write_text("version 2")
    assert loaders.run("--only", "fake")[0] == ["watched"]


def test_loader_reruns_when_an_input_is_changed_added_or_removed(loaders):
    loaders.run()
    # Same size, newer time: a file downloaded again.
    stat = loaders.input.stat()
    os.utime(loaders.input, ns=(stat.st_atime_ns, stat.st_mtime_ns + 10**9))
    assert loaders.run("--only", "fake")[0] == ["watched"]
    assert loaders.run("--only", "fake")[0] == []

    new = loaders.input.with_name("second.csv")
    new.touch()
    assert loaders.run("--only", "fake")[0] == ["watched"]
    new.unlink()
    assert loaders.run("--only", "fake")[0] == ["watched"]


def test_download_bookkeeping_does_not_cause_a_rerun(loaders):
    loaders.run()
    loaders.input.with_name("data.csv.meta.json").touch()
    loaders.input.with_name("other.csv.part").touch()
    assert loaders.run("--only", "fake")[0] == []


def test_failed_loader_does_not_stop_others_and_is_retried(loaders, capsys):
    loaders.error = RuntimeError("bad file")
    assert loaders.run() == (["watched", "unwatched"], 1)
    assert "FAILED  fake.watched: RuntimeError: bad file" in capsys.readouterr().out
    loaders.error = None
    assert loaders.run("--only", "fake") == (["watched"], 0)
