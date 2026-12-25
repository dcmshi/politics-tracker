"""Guards for speed, memory and download size: what is kept parsed, how queries end, how big files are."""

import gzip
import re
import zipfile
import zlib
from datetime import date
from pathlib import Path

import pytest

from export.common import QUERIES
from ingest import common, parsed

DATA = Path(__file__).parents[1] / "web" / "static" / "data"

# --- Parsed files ---------------------------------------------------------------

COLUMNS = {"word": str, "day": date}
WORDS = {"b": "bee"}
opened = []


def read(path):
    """A parser: one row per line."""
    opened.append(path.name)
    return [{"word": spell(line), "day": None} for line in path.read_text().split()]


def spell(word):
    return WORDS.get(word, word)


@pytest.fixture
def folder(raw_dir):
    path = raw_dir / "spider" / "pages"
    path.mkdir(parents=True)
    return path


@pytest.fixture
def pages(folder):
    """Write files where a spider would, and read them the way a loader does."""

    def run(**texts):
        for name, text in texts.items():
            (folder / f"{name}.txt").write_text(text)
        opened.clear()
        return parsed.parsed_dicts(common.raw_files("spider", "pages"), read, COLUMNS)

    return run


def words(rows):
    return [row["word"] for row in rows]


def test_a_file_is_opened_again_only_if_it_changed(pages, folder, monkeypatch):
    monkeypatch.setattr(parsed, "FILES_PER_BATCH", 1)
    assert words(pages(one="a b", two="c")) == ["a", "bee", "c"]
    assert opened == ["one.txt", "two.txt"]
    assert words(pages()) == ["a", "bee", "c"]
    assert opened == []
    assert words(pages(one="a longer", three="d")) == [
        "a",
        "longer",
        "d",
        "c",
    ]  # in the order of the addresses
    assert opened == ["one.txt", "three.txt"]
    (folder / "two.txt").unlink()
    assert words(pages()) == ["a", "longer", "d"]
    assert opened == []
    # What is no longer needed is deleted.
    assert len(list(parsed.cache_folder(read).glob("*.parquet"))) == 2


def test_one_changed_file_has_its_batch_read_again(pages):
    pages(one="a", two="c")
    assert words(pages(two="changed")) == ["a", "changed"]
    assert opened == ["one.txt", "two.txt"]


def test_all_files_are_read_again_if_the_code_or_a_constant_changed(pages, monkeypatch):
    pages(one="b")
    monkeypatch.setitem(WORDS, "b", "wasp")
    monkeypatch.setattr(parsed, "OURS", ("ingest", "tests", "test_performance"))
    assert words(pages()) == ["wasp"]
    before = parsed.code_version(read, COLUMNS)
    assert before == parsed.code_version(read, COLUMNS)
    # A function that the parser calls counts too, and so do the columns.
    monkeypatch.setitem(globals(), "spell", lambda word: word.upper())
    assert parsed.code_version(read, COLUMNS) != before
    assert parsed.code_version(read, {"word": str}) != parsed.code_version(read, COLUMNS)


def test_a_run_that_stopped_goes_on_from_there(pages, folder, monkeypatch):
    monkeypatch.setattr(parsed, "FILES_PER_BATCH", 1)
    bad = folder / "two.txt"
    bad.write_bytes(b"\xff\xfe\xff")
    monkeypatch.setattr(Path, "read_text", failing(Path.read_text, bad))
    with pytest.raises(OSError):
        pages(one="a")
    monkeypatch.undo()
    monkeypatch.setattr(common, "RAW_DIR", folder.parents[1])
    assert words(pages(two="c")) == ["a", "c"]
    assert opened == ["two.txt"]


def failing(read_text, bad):
    def read_or_fail(path, *arguments, **options):
        if path == bad:
            raise OSError("cannot be read")
        return read_text(path, *arguments, **options)

    return read_or_fail


def test_rows_can_be_used_in_sql(pages, con):
    pages(one="a b", two="")
    rows = parsed.parsed_rows(common.raw_files("spider", "pages"), read, COLUMNS)
    con.execute(f"CREATE TABLE kept AS SELECT * FROM {rows}")
    assert con.execute("SELECT * FROM kept").fetchall() == [("a", None), ("bee", None)]
    # A column without a value has the type it was given, not a guess.
    assert [row[1] for row in con.execute("DESCRIBE kept").fetchall()] == ["VARCHAR", "DATE"]


def test_the_constants_in_a_version_are_written_the_same_every_time():
    assert parsed._written({"b", "a"}) == "{'a', 'b'}"
    assert parsed._written({"k": [re.compile("x" * 300, re.I)]}).count("x") == 300


@pytest.mark.parametrize("way", [zipfile.ZIP_DEFLATED, zipfile.ZIP_STORED])
def test_a_zipped_csv_is_read_without_unpacking_it(raw_dir, con, way):
    path = raw_dir / "gifts.zip"
    with zipfile.ZipFile(path, "w", way) as archive:
        archive.writestr("read me.txt", "not this one")
        archive.writestr("folder/Gifts.csv", "name,amount\n" + "".join(f"Zoë {i},{i}\n" for i in range(5000)))
    with common.zipped_csv(path) as csv:
        found = con.execute(f"SELECT count(*), sum(amount), max(name) FROM {common.sql_path(csv)}").fetchone()
        assert (csv.stat().st_size < 60_000) == (way == zipfile.ZIP_DEFLATED)
    assert found == (5000, 12_497_500, "Zoë 999")
    assert not csv.exists()


@pytest.mark.parametrize("place", range(100, 1000, 100))
def test_a_damaged_zip_is_not_loaded(raw_dir, place):
    """DuckDB alone would load wrong rows from about half of these without a word."""
    path = raw_dir / "gifts.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("gifts.csv", "amount\n" + "".join(f"{i * 7919 % 10007}\n" for i in range(5000)))
    content = bytearray(path.read_bytes())
    content[place] ^= 4
    path.write_bytes(content)
    with pytest.raises((zipfile.BadZipFile, zlib.error)), common.zipped_csv(path):
        pass


# --- The database -----------------------------------------------------------------


def test_long_texts_are_compressed(con):
    # As in the CanadaBuys notices: some hundred letters each, and a few texts of many pages.
    con.execute("""
        CREATE TABLE raw.notices AS
        SELECT repeat('Supply of ' || md5(range::VARCHAR), CASE WHEN range % 1000 = 0 THEN 3000 ELSE 10 END) AS text
        FROM range(20000)
    """)
    con.execute("CHECKPOINT")
    kinds = con.execute(
        "SELECT DISTINCT compression FROM pragma_storage_info('raw.notices') WHERE segment_type = 'VARCHAR'"
    ).fetchall()
    assert kinds == [("ZSTD",)]


def outermost(sql):
    """A query without comments, quoted text and everything in brackets, in capitals."""
    sql = re.sub(r"'(?:[^']|'')*'", "''", re.sub(r"--[^\n]*", "", sql))
    while (shorter := re.sub(r"\([^()]*\)", "", sql)) != sql:
        sql = shorter
    return " ".join(sql.upper().split())


QUERY_FILES = sorted(path for path in QUERIES.glob("*.sql") if not path.name.startswith("setup_"))


@pytest.mark.parametrize("path", QUERY_FILES, ids=lambda path: path.stem)
def test_a_query_with_several_rows_orders_them(path):
    """Without an order, the same database could give different files."""
    text = outermost(path.read_text(encoding="utf-8"))
    if "ORDER BY" not in text:
        final = text[text.rindex("SELECT ") :].split(" FROM ")[0]
        assert "GROUP BY" not in text and re.search(r"\b(COUNT|SUM|MAX|MIN|COALESCE)\b", final), (
            f"{path.name} needs an ORDER BY"
        )


# --- What a reader downloads --------------------------------------------------------

# In thousands of bytes, compressed as the host sends them. A page's own file is part of the page;
# the others are fetched when a reader gets to them. If a file grows past this, move its longest
# list to a file of its own (LISTS in export/pages/__init__.py) before raising the limit.
PAGE_LIMIT, LIST_LIMIT = 280, 340


def test_no_data_file_is_too_big_to_download():
    sizes = {
        path.relative_to(DATA).as_posix(): len(gzip.compress(path.read_bytes(), 6)) / 1000
        for path in DATA.rglob("*.json")
        if path.stat().st_size > PAGE_LIMIT * 1000
    }
    too_big = {
        name: round(size)
        for name, size in sizes.items()
        if size > (LIST_LIMIT if "/" in name else PAGE_LIMIT)
    }
    assert not too_big, f"thousands of bytes, compressed: {too_big}"
