"""Helpers shared by every loader.

A loader is a function ``load(con)`` that reads files under data/raw/ and
writes rows into one or more ``core`` tables with :func:`replace_source`.
Loaders must be safe to run again: each run replaces that loader's rows.
"""

import os
import re
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
DEFAULT_DB = ROOT / "data" / "tracker.duckdb"
SCHEMA_SQL = Path(__file__).with_name("schema.sql")
# Columns whose texts are this long on average (bytes) are compressed with zstd. DuckDB's own limit,
# 4096, leaves the CanadaBuys descriptions as they are: 115 MB of an 849 MB file.
SETTINGS = "SET zstd_min_string_length = 250"


def connect(db_path=None):
    """Open the database and make sure the standard tables exist."""
    path = Path(db_path) if db_path else DEFAULT_DB
    path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(path))
    con.execute(SETTINGS)
    con.execute(SCHEMA_SQL.read_text(encoding="utf-8"))
    update_columns(con)
    update_checks(con)
    return con


def update_columns(con):
    """Give an older database's core tables the columns and types in schema.sql.

    CREATE TABLE IF NOT EXISTS leaves an existing table as it is, so without
    this a change in schema.sql would only apply to new databases.
    """
    query = """SELECT table_name, column_name, data_type FROM duckdb_columns()
               WHERE schema_name = 'core' AND database_name = current_database()"""
    with duckdb.connect() as blank:
        blank.execute(SCHEMA_SQL.read_text(encoding="utf-8"))
        wanted = {(table, column): kind for table, column, kind in blank.execute(query).fetchall()}
    present = {(table, column): kind for table, column, kind in con.execute(query).fetchall()}
    for (table, column), kind in wanted.items():
        if (table, column) not in present:
            con.execute(f"ALTER TABLE core.{table} ADD COLUMN {column} {kind}")
        elif present[table, column] != kind:
            con.execute(f"ALTER TABLE core.{table} ALTER {column} SET DATA TYPE {kind}")


def update_checks(con):
    """Give an older database's core tables the lists of allowed words in schema.sql.

    DuckDB cannot change a CHECK on an existing table, so a table whose checks differ is
    made again and its rows are copied. If a row breaks a new check, nothing changes.
    """
    query = """SELECT table_name, list_sort(list(expression)) FROM duckdb_constraints()
               WHERE schema_name = 'core' AND constraint_type = 'CHECK' AND database_name = current_database()
               GROUP BY table_name"""
    schema = SCHEMA_SQL.read_text(encoding="utf-8")
    with duckdb.connect() as blank:
        blank.execute(schema)
        wanted = dict(blank.execute(query).fetchall())
    present = dict(con.execute(query).fetchall())
    changed = [table for table, checks in wanted.items() if present.get(table) != checks]
    if not changed:
        return
    con.execute("BEGIN")
    try:
        for table in changed:
            con.execute(f"ALTER TABLE core.{table} RENAME TO {table}_before")
        con.execute(schema)
        for table in changed:
            con.execute(f"INSERT INTO core.{table} BY NAME SELECT * FROM core.{table}_before")
            con.execute(f"DROP TABLE core.{table}_before")
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise


WORTH_COMPACTING = 0.05  # share of the file that is unused


def compact(db_path=None):
    """Rewrite the database file without the space left by replaced rows.

    Returns the size before and after, in bytes. The copy replaces the
    original only once it holds the same number of rows in every table. A file
    with little unused space is left as it is.
    """
    path = Path(db_path) if db_path else DEFAULT_DB
    copy = path.with_suffix(".compact")
    copy.unlink(missing_ok=True)
    before = path.stat().st_size
    with duckdb.connect(str(path), read_only=True) as con:
        used = con.execute("SELECT total_blocks, free_blocks FROM pragma_database_size()").fetchone()
    if used and used[1] < WORTH_COMPACTING * used[0]:
        return before, before
    with duckdb.connect() as con:
        con.execute(SETTINGS)
        con.execute(f"ATTACH {sql_path(path)} AS old; ATTACH {sql_path(copy)} AS new")
        con.execute("COPY FROM DATABASE old TO new")
        counts = {"old": {}, "new": {}}
        for name, schema, table in con.execute(
            "SELECT database_name, schema_name, table_name FROM duckdb_tables() WHERE database_name IN ('old', 'new')"
        ).fetchall():
            row = con.execute(f'SELECT count(*) FROM {name}."{schema}"."{table}"').fetchone()
            counts[name][schema, table] = row[0] if row else None
        if counts["old"] != counts["new"]:
            raise RuntimeError(f"{copy} does not match {path}; the original was kept")
    copy.replace(path)
    return before, path.stat().st_size


# Folders the loader that is currently running has read, as (spider, name).
# The runner uses this to skip a loader next time if those folders (and the
# loader's code) have not changed.
inputs_read = set()


# In place of a spider's name: what the analysis step read from documents, under data/extracted/.
EXTRACTED = "extracted"


def input_folder(spider, name):
    """The folder a loader names as (spider, name)."""
    return (RAW_DIR.parent / EXTRACTED if spider == EXTRACTED else RAW_DIR / spider) / name


def note_input(spider, name):
    """Record that the running loader reads data/raw/<spider>/<name>/.

    raw_files() does this automatically; call it directly only when a loader
    lists a folder some other way.
    """
    inputs_read.add((spider, name))


def raw_files(spider, name, pattern="*"):
    """Sorted files under data/raw/<spider>/<name>/ matching a glob pattern."""
    note_input(spider, name)
    folder = input_folder(spider, name)
    return sorted(p for p in file_states(folder.glob(pattern)) if not p.name.endswith(".meta.json"))


def file_states(paths):
    """{path: (size, time of the last change)} for those of ``paths`` that are files.

    Reads each folder's list instead of asking about its files one by one, which takes minutes
    for thousands of files on a hard disk.
    """
    paths = set(paths)
    return {
        path: state
        for folder in {path.parent for path in paths}
        for path, state in folder_states(folder)
        if path in paths
    }


def folder_states(folder, below=False):
    """(path, (size, time of the last change)) of each file in a folder, and ``below`` it if asked."""
    with os.scandir(folder) as entries:
        for entry in entries:
            if entry.is_file():
                state = entry.stat()
                yield Path(entry.path), (state.st_size, state.st_mtime_ns)
            elif below and entry.is_dir():
                yield from folder_states(entry.path, below)


def first_match(pattern, text):
    """The first part of ``text`` matching a regular expression; an error if there is none."""
    match = re.search(pattern, text)
    if not match:
        raise ValueError(f"nothing matches {pattern!r} in {text!r}")
    return match[0]


def full_match(pattern, text):
    """The match of the whole of ``text`` with a regular expression; an error if it does not fit."""
    match = re.fullmatch(pattern, text)
    if not match:
        raise ValueError(f"{text!r} does not fit {pattern!r}")
    return match


def sql_path(path):
    """A file path as a SQL string literal (forward slashes, quotes escaped)."""
    return "'" + Path(path).as_posix().replace("'", "''") + "'"


def replace_source(con, table, source, select_sql, params=None):
    """Replace all rows a loader previously wrote to a core table.

    ``select_sql`` must return columns named like the target table's columns
    (any order, missing ones become NULL). ``level`` must be in the select;
    ``source`` is added here. Rows are stored sorted: the tables come out about
    a fifth smaller, and the same rows always end up in the same order.
    """
    con.execute("BEGIN")
    try:
        con.execute(f"DELETE FROM {table} WHERE source = ?", [source])
        con.execute(
            f"INSERT INTO {table} BY NAME SELECT ? AS source, q.* FROM ({select_sql}) AS q ORDER BY ALL",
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
