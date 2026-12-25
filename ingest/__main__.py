"""Run loaders:  uv run python -m ingest [--only name,name] [--force] [--db path] [--list] [--compact]

Loader names look like ``federal.contracts``. Each module in LOADER_MODULES
exposes ``LOADERS``, a dict of short name -> function taking a connection.

Runs are incremental: a loader is skipped when neither its code nor the raw
folders it read last time have changed. ``--force`` runs everything selected.
``--compact`` runs no loader; it rewrites the file without unused space, if
there is enough of it to matter. ``pipeline.py ingest`` does both.
"""

import argparse
import hashlib
import importlib
import json
import re
import sys
import time
from pathlib import Path

from ingest import common
from ingest.common import connect
from tracker_scrapers.held import is_held

LOADER_MODULES = [
    "reference",
    "federal",
    "public_accounts",
    "canadabuys",
    "apis",  # before parliament and toronto, which take sponsors and meeting dates from it
    "parliament",
    "ontario",
    "ontario_pages",
    "toronto",
    "legislatures",
    "health",
    "donations",
    "lobbying",
    "disclosures",
    "transport",
    "transit_reports",
    "wait_times",
    "reports",
    "accountability",
    "government_finances",
    "federal_finances",
    "ontario_finances",
    "city_finances",
    "analysis",
]


def collect():
    """All loaders as {"module.short_name": (function, module file path)}."""
    loaders = {}
    for module_name in LOADER_MODULES:
        try:
            module = importlib.import_module(f"ingest.{module_name}")
        except ModuleNotFoundError as error:
            if error.name != f"ingest.{module_name}":
                raise
            continue
        assert module.__file__  # always set for a module loaded from a .py file
        for short, function in module.LOADERS.items():
            loaders[f"{module_name}.{short}"] = (function, Path(module.__file__))
    return loaders


def code_files(module_file):
    """A loader's module and the other loader modules it takes helpers from, directly or not.

    ingest/common.py is left out: it holds no parsing, and a change to it would reload everything.
    """
    found, waiting = [], [module_file]
    while waiting:
        path = waiting.pop()
        found.append(path)
        names = re.findall(r"^from ingest\.(\w+) import", path.read_text(encoding="utf-8"), re.M)
        waiting += [
            other
            for name in sorted(set(names) - {"common"})
            if (other := path.with_name(f"{name}.py")) not in [*found, *waiting] and other.exists()
        ]
    return sorted(found)


def fingerprint(module_file, inputs):
    """Hash of a loader's code (see code_files) and of every file in the folders it reads.

    Files are identified by path, size and modification time, which is enough
    to notice a new, removed or re-downloaded file without reading gigabytes.
    A dataset that is held counts as changed when it no longer is, as its data then moves.
    """
    digest = hashlib.sha256()
    for path in code_files(module_file):
        digest.update(path.read_bytes())
    for spider, name in sorted(inputs):
        folder = common.input_folder(spider, name)
        if is_held(spider, name):
            digest.update(f"{spider}/{name}:held".encode())
        if not folder.exists():
            digest.update(f"{spider}/{name}:missing".encode())
            continue
        for path, (size, changed) in sorted(common.folder_states(folder, below=True)):
            # Download bookkeeping files change without the data changing.
            if not path.name.endswith((".meta.json", ".part")):
                relative = f"{spider}/{name}/{path.relative_to(folder).as_posix()}"
                digest.update(f"{relative}|{size}|{changed}".encode())
    return digest.hexdigest()


def last_run(con, name):
    """(fingerprint, inputs) of a loader's last run, or (None, []) if it has not run or failed."""
    row = con.execute("SELECT fingerprint, inputs FROM core.load_state WHERE loader = ?", [name]).fetchone()
    return (row[0], [tuple(pair) for pair in json.loads(row[1])]) if row else (None, [])


def is_current(con, name, module_file):
    found, inputs = last_run(con, name)
    # A loader with no recorded inputs reads something we cannot watch, so run it.
    return bool(inputs) and fingerprint(module_file, inputs) == found


def run_loader(con, name, function, module_file):
    _, inputs = last_run(con, name)
    before = fingerprint(module_file, inputs)
    common.inputs_read.clear()
    # A loader that fails may have replaced some of its tables, so it must not pass for current.
    con.execute("DELETE FROM core.load_state WHERE loader = ?", [name])
    function(con)
    if inputs and before != fingerprint(module_file, inputs):
        # A spider saved a file meanwhile, which the loader may not have seen.
        print(f"note    {name}: its files changed while it ran, so it will run again next time")
        return
    inputs = sorted(common.inputs_read)
    con.execute(
        "INSERT OR REPLACE INTO core.load_state (loader, fingerprint, inputs, loaded_at) "
        "VALUES (?, ?, ?, current_timestamp)",
        [name, fingerprint(module_file, inputs), json.dumps(inputs)],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only", default="", help="comma-separated loader names or module prefixes")
    parser.add_argument("--force", action="store_true", help="run even if inputs are unchanged")
    parser.add_argument("--db", default=None, help="database file (default data/tracker.duckdb)")
    parser.add_argument("--list", action="store_true", help="list loaders and exit")
    parser.add_argument(
        "--compact", action="store_true", help="rewrite the file without unused space and exit"
    )
    args = parser.parse_args()

    if args.compact:
        before, after = common.compact(args.db)
        print(
            f"compacted {before / 1e6:,.0f} MB to {after / 1e6:,.0f} MB"
            if after != before
            else "nothing to reclaim"
        )
        return 0
    loaders = collect()
    if args.list:
        print("\n".join(loaders))
        return 0
    wanted = [w.strip() for w in args.only.split(",") if w.strip()]
    unknown = sorted(set(wanted) - set(loaders) - {name.split(".")[0] for name in loaders})
    if unknown:
        parser.error(f"unknown loader: {', '.join(unknown)}")
    if wanted:
        loaders = {n: v for n, v in loaders.items() if n in wanted or n.split(".")[0] in wanted}

    con = connect(args.db)
    failed, ran = [], 0
    for name, (function, module_file) in loaders.items():
        if not args.force and is_current(con, name, module_file):
            print(f"same    {name}")
            continue
        started = time.time()
        try:
            run_loader(con, name, function, module_file)
            ran += 1
            print(f"ok      {name}  ({time.time() - started:.1f}s)")
        except Exception as error:  # keep going so one bad source doesn't block the rest
            failed.append(name)
            print(f"FAILED  {name}: {type(error).__name__}: {error}")

    # Sector mapping is cheap and depends on the seed file, so always re-apply.
    from ingest import sectors

    sectors.apply(con)
    print(f"{ran} loaded, {len(loaders) - ran - len(failed)} unchanged, {len(failed)} failed")
    con.close()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
