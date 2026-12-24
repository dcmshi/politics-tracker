"""Helpers shared by every loader.

A loader is a function ``load(con)`` that reads files under data/raw/ and
writes rows into one or more ``core`` tables with :func:`replace_source`.
Loaders must be safe to run again: each run replaces that loader's rows.
"""

import re
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
DEFAULT_DB = ROOT / "data" / "tracker.duckdb"
SCHEMA_SQL = Path(__file__).with_name("schema.sql")


def connect(db_path=None):
    """Open the database and make sure the standard tables exist."""
    path = Path(db_path) if db_path else DEFAULT_DB
    path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(path))
    con.execute(SCHEMA_SQL.read_text(encoding="utf-8"))
    return con


# Folders the loader that is currently running has read, as (spider, name).
# The runner uses this to skip a loader next time if those folders (and the
# loader's code) have not changed.
inputs_read = set()


def note_input(spider, name):
    """Record that the running loader reads data/raw/<spider>/<name>/.

    raw_files() does this automatically; call it directly only when a loader
    lists a folder some other way.
    """
    inputs_read.add((spider, name))


def raw_files(spider, name, pattern="*"):
    """Sorted files under data/raw/<spider>/<name>/ matching a glob pattern."""
    note_input(spider, name)
    folder = RAW_DIR / spider / name
    return sorted(p for p in folder.glob(pattern) if p.is_file() and not p.name.endswith(".meta.json"))


def first_match(pattern, text):
    """The first part of ``text`` matching a regular expression; an error if there is none."""
    match = re.search(pattern, text)
    if not match:
        raise ValueError(f"nothing matches {pattern!r} in {text!r}")
    return match[0]


def sql_path(path):
    """A file path as a SQL string literal (forward slashes, quotes escaped)."""
    return "'" + Path(path).as_posix().replace("'", "''") + "'"


def replace_source(con, table, source, select_sql, params=None):
    """Replace all rows a loader previously wrote to a core table.

    ``select_sql`` must return columns named like the target table's columns
    (any order, missing ones become NULL). ``level`` must be in the select;
    ``source`` is added here.
    """
    con.execute("BEGIN")
    try:
        con.execute(f"DELETE FROM {table} WHERE source = ?", [source])
        con.execute(
            f"INSERT INTO {table} BY NAME SELECT ? AS source, q.* FROM ({select_sql}) AS q",
            [source, *(params or [])],
        )
        count = con.execute(f"SELECT count(*) FROM {table} WHERE source = ?", [source]).fetchone()[0]
        con.execute(
            "INSERT INTO core.load_log (source, core_table, row_count) VALUES (?, ?, ?)",
            [source, table, count],
        )
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    return count
