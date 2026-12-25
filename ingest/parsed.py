"""Files that are slow to read, kept parsed: thousands of small pages, XML and CSV files.

Opening the files takes minutes (they are scattered over the disk), while parsing them takes
seconds. So the rows of each file are kept as Parquet under data/cache/parsed/, and a file is opened
again only if its size or time changed, or if the code that reads it did. The folder can be deleted
at any time: the next run makes it again.
"""

import hashlib
import inspect
import json
import re
import types
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import polars as pl

from ingest import common

# A batch is one Parquet file. If one file of a batch changes, the whole batch is read again.
FILES_PER_BATCH = 400
READERS = 8  # files fetched at once
FORMAT = 1  # of the cache itself
OURS = ("ingest",)  # packages whose code is part of a parser's version


def cache_folder(parse):
    """Where the rows of a parser are kept."""
    module = parse.__module__.removeprefix("ingest.")
    return common.RAW_DIR.parent / "cache" / "parsed" / f"{module}.{parse.__name__.strip('_')}"


def parsed_rows(files, parse, columns):
    """The rows of all ``files`` as SQL to select from, in the order of the files' addresses.

    ``parse(path)`` gives the dicts of one file. They may depend on nothing but the file and the
    code: join other sources to the result. ``columns`` is {name: Python or polars type}.
    Pass a parser all its files at once: what it read of files not among them is forgotten.
    """
    paths = ", ".join(map(common.sql_path, _batches(files, parse, columns)))
    return f"(SELECT * EXCLUDE (_file, _row) FROM read_parquet([{paths}]) ORDER BY _file, _row)"


def parsed_dicts(files, parse, columns):
    """The same rows as a list of dicts, for a loader that goes on working with them in Python."""
    paths = _batches(files, parse, columns)
    return pl.read_parquet(paths).sort("_file", "_row").drop("_file", "_row").to_dicts() if paths else []


def _batches(files, parse, columns):
    """The Parquet files that hold the rows of all ``files``, after reading those not known yet."""
    folder = cache_folder(parse)
    folder.mkdir(parents=True, exist_ok=True)
    index_file = folder / "index.json"
    version = code_version(parse, columns)
    index = json.loads(index_file.read_text(encoding="utf-8")) if index_file.exists() else {}
    batches = index.get("batches", {}) if index.get("version") == version else {}

    states = {
        path.relative_to(common.RAW_DIR).as_posix(): (path, list(state))
        for path, state in common.file_states(files).items()
    }
    current = {
        name: found
        for name, found in batches.items()
        if (folder / name).exists()
        and all(file in states and states[file][1] == state for file, state in found.items())
    }
    known = {file for found in current.values() for file in found}
    unread = sorted(set(states) - known)
    for start in range(0, len(unread), FILES_PER_BATCH):
        batch = unread[start : start + FILES_PER_BATCH]
        name = f"{uuid4().hex}.parquet"
        _fetch([states[file][0] for file in batch])
        rows = [
            {**row, "_file": file, "_row": number}
            for file in batch
            for number, row in enumerate(parse(states[file][0]))
        ]
        pl.DataFrame(rows, schema={**columns, "_file": str, "_row": int}, orient="row").write_parquet(
            folder / name
        )
        current[name] = {file: states[file][1] for file in batch}
        # After every batch, so that a run that is stopped goes on from there.
        _save(index_file, {"version": version, "batches": current})
    if current != index.get("batches"):
        _save(index_file, {"version": version, "batches": current})
        for name in index.get("batches", {}).keys() - current.keys():
            (folder / name).unlink(missing_ok=True)
    return [folder / name for name in sorted(current)]


def _fetch(paths):
    """Bring files into the system's memory, so that the parser need not wait for the disk.

    A hard disk that knows several requests at once takes the shortest way past them: measured on
    2,400 saved pages, 15 milliseconds a file in place of 61.
    """

    def read(path):
        path.read_bytes()  # not returned, so that only a few files are held at once

    with ThreadPoolExecutor(READERS) as readers:
        list(readers.map(read, paths))


def _save(path, content):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(content), encoding="utf-8")
    temporary.replace(path)


# --- Has the code changed? ------------------------------------------------------


def code_version(parse, columns):
    """A hash of a parser's code: its own, and every function and constant of ours that it uses."""
    found = {}
    _collect(parse, found)
    parts = [str(FORMAT), repr(list(columns.items())), *(f"{name}={found[name]}" for name in sorted(found))]
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()


def _collect(thing, found):
    """Add to ``found`` the source of a function or class of ours and of all it refers to by name."""
    name = f"{thing.__module__}.{thing.__qualname__}"
    if name in found:
        return
    found[name] = inspect.getsource(thing)
    functions = (
        [inspect.unwrap(thing)]
        if inspect.isfunction(thing)
        else [
            inspect.unwrap(getattr(value, "__func__", getattr(value, "fget", None) or value))
            for value in vars(thing).values()
            if inspect.isfunction(value) or isinstance(value, staticmethod | classmethod | property)
        ]
    )
    for function in functions:
        for used in _names(function.__code__):
            if used in function.__globals__:
                _add(f"{function.__module__}.{used}", function.__globals__[used], found)


def _names(code):
    """Names that a function's code looks up, those in its inner functions included."""
    inner = (part for part in code.co_consts if isinstance(part, types.CodeType))
    return set(code.co_names).union(*map(_names, inner))


def _add(name, value, found):
    if inspect.ismodule(value):
        if value.__name__.split(".")[0] in OURS:  # which of its parts are used is not looked into
            found[name] = inspect.getsource(value)
        else:
            found[name] = str(getattr(value, "__version__", ""))
    elif inspect.isfunction(value) or inspect.isclass(value):
        if value.__module__.split(".")[0] in OURS:
            _collect(value, found)
    else:
        found[name] = _written(value)


def _written(value):
    """A constant as text that is the same in every run: sets have no order of their own."""
    if isinstance(value, re.Pattern):
        return f"{value.pattern!r} {value.flags}"
    if isinstance(value, set | frozenset):
        return f"{{{', '.join(sorted(map(_written, value)))}}}"
    if isinstance(value, dict):
        return f"{{{', '.join(f'{_written(key)}: {_written(item)}' for key, item in value.items())}}}"
    if isinstance(value, list | tuple):
        return f"[{', '.join(map(_written, value))}]"
    return repr(value)
