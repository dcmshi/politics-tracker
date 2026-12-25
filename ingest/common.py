"""Helpers shared by every loader.

A loader is a function ``load(con)`` that reads files under data/raw/ and
writes rows into one or more ``core`` tables with :func:`replace_source`.
Loaders must be safe to run again: each run replaces that loader's rows.
"""

import csv
import os
import re
import struct
import zipfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb

from tracker_scrapers.held import is_held

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
DEFAULT_DB = ROOT / "data" / "tracker.duckdb"
SCHEMA_SQL = Path(__file__).with_name("schema.sql")
# Columns whose texts are this long on average (bytes) are compressed with zstd. DuckDB's own limit,
# 4096, leaves the CanadaBuys descriptions as they are: 115 MB of an 849 MB file.
# More threads than 8 are no faster, as the loaders wait for the disk, and take more memory. Work that
# does not fit in the memory limit goes on in a file beside the database.
SETTINGS = (
    f"SET zstd_min_string_length = 250; SET threads = {min(8, os.cpu_count() or 8)}; SET memory_limit = '6GB'"
)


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


def made_by_another(con, table):
    """Whether a table that another loader makes from the same files is there to be read.

    Call it last. If the table is missing, as when only one of the two loaders is run, no inputs are
    recorded, so the runner does not take this loader for current and runs it again next time.
    """
    schema, name = table.split(".")
    found = con.execute(
        "SELECT 1 FROM duckdb_tables() WHERE schema_name = ? AND table_name = ?", [schema, name]
    ).fetchone()
    if not found:
        inputs_read.clear()
    return found is not None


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


@contextmanager
def zipped_csv(path):
    """The one CSV in a zip file, as a file beside the database that DuckDB can read.

    It is not unpacked: zip and gzip compress alike and differ only in what stands around the data,
    so the data is copied into a gzip file as it is. The largest, 215 MB, would unpack to 4 GB. A file
    of up to some 200 MB is loaded faster if it is unpacked, as DuckDB then reads several parts at once.
    """
    with TemporaryDirectory(dir=RAW_DIR.parent) as folder:
        with zipfile.ZipFile(path) as archive:
            (entry,) = [item for item in archive.infolist() if item.filename.lower().endswith(".csv")]
            with archive.open(entry) as check:  # an error if it is damaged, which DuckDB does not notice
                while check.read(1024 * 1024):
                    pass
        if entry.compress_type not in (zipfile.ZIP_DEFLATED, zipfile.ZIP_STORED):
            raise ValueError(f"{Path(path).name} is compressed in another way than zip files usually are")
        packed = entry.compress_type == zipfile.ZIP_DEFLATED
        target = Path(folder, "data.csv.gz" if packed else "data.csv")
        with open(path, "rb") as source, open(target, "wb") as copy:
            source.seek(entry.header_offset + 26)  # where the entry gives the length of its name and notes
            source.seek(sum(struct.unpack("<HH", source.read(4))), os.SEEK_CUR)
            if packed:
                copy.write(b"\x1f\x8b\x08" + bytes(6) + b"\xff")
            left = entry.compress_size
            while piece := source.read(min(left, 16 * 1024 * 1024)):
                copy.write(piece)
                left -= len(piece)
            if packed:
                copy.write(struct.pack("<II", entry.CRC, entry.file_size % 2**32))
        yield target


def table_from_rows(con, table, columns, rows):
    """Create a table from Python rows. ``columns`` maps names to SQL types.

    The rows go through a temporary CSV file, which is far faster than
    executemany and, unlike data frames, needs no extra packages.
    """
    rows = list(rows)
    if not rows:  # DuckDB cannot read a file with nothing in it
        fields = ", ".join(f"{name} {kind}" for name, kind in columns.items())
        con.execute(f"CREATE OR REPLACE TABLE {table} ({fields})")
        return
    with TemporaryDirectory() as folder:
        path = Path(folder) / "rows.csv"
        with path.open("w", encoding="utf-8", newline="") as file:
            csv.writer(file).writerows(rows)
        types = ", ".join(f"'{name}': '{kind}'" for name, kind in columns.items())
        con.execute(f"""
            CREATE OR REPLACE TABLE {table} AS
            SELECT * FROM read_csv({sql_path(path)}, header=false, delim=',', quote='"', escape='"',
                                   nullstr='', columns={{{types}}})
        """)


@dataclass(frozen=True)
class Shelf:
    """The schemas a loader writes to: raw and core, or ``held`` in place of both."""

    raw: str = "raw"
    core: str = "core"


def shelf(con, source, spider, name=None, raw=(), core=()):
    """Where a loader puts a dataset: apart, in schema held, if it may not be published.

    ``raw`` and ``core`` name the tables the source fills. What an earlier run left of them on the
    other side is removed, so that the data moves when its mark in sources.yaml changes. A table of
    schema core gets a twin of the same columns in schema held.
    """
    held = is_held(spider, name)
    for table in raw:
        con.execute(f"DROP TABLE IF EXISTS {'raw' if held else 'held'}.{table}")
    for table in core:
        twin = _columns(con, "held", table)
        if twin and twin != _columns(con, "core", table):
            con.execute(f"DROP TABLE held.{table}")  # its rows are written again by their loaders
        con.execute(f"CREATE TABLE IF NOT EXISTS held.{table} AS FROM core.{table} LIMIT 0")
        con.execute(f"DELETE FROM {'core' if held else 'held'}.{table} WHERE source = ?", [source])
    con.execute(f"DELETE FROM {'core' if held else 'held'}.load_log WHERE source = ?", [source])
    return Shelf("held", "held") if held else Shelf()


def _columns(con, schema, table):
    return con.execute(
        "SELECT column_name, data_type FROM duckdb_columns() WHERE schema_name = ? AND table_name = ? "
        "AND database_name = current_database() ORDER BY column_index",
        [schema, table],
    ).fetchall()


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
        schema = table.split(".")[0]  # held or core; each has a log of its own
        con.execute(
            f"INSERT INTO {schema}.load_log (source, core_table, row_count) VALUES (?, ?, ?)",
            [source, table, count],
        )
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    return count
