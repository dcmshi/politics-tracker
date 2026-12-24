"""Run loaders:  uv run python -m ingest [--only name,name] [--db path] [--list]

Loader names look like ``federal.contracts``. Each module in LOADER_MODULES
exposes ``LOADERS``, a dict of short name -> function taking a connection.
"""

import argparse
import importlib
import sys
import time

from ingest.common import connect

LOADER_MODULES = ["reference", "federal", "parliament", "ontario", "toronto"]


def collect():
    loaders = {}
    for module_name in LOADER_MODULES:
        try:
            module = importlib.import_module(f"ingest.{module_name}")
        except ModuleNotFoundError as error:
            if error.name != f"ingest.{module_name}":
                raise
            continue
        for short, function in module.LOADERS.items():
            loaders[f"{module_name}.{short}"] = function
    return loaders


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only", default="", help="comma-separated loader names or module prefixes")
    parser.add_argument("--db", default=None, help="database file (default data/tracker.duckdb)")
    parser.add_argument("--list", action="store_true", help="list loaders and exit")
    args = parser.parse_args()

    loaders = collect()
    if args.list:
        print("\n".join(loaders))
        return 0
    wanted = [w.strip() for w in args.only.split(",") if w.strip()]
    if wanted:
        loaders = {n: f for n, f in loaders.items()
                   if n in wanted or n.split(".")[0] in wanted}

    con = connect(args.db)
    failed = []
    for name, function in loaders.items():
        started = time.time()
        try:
            function(con)
            print(f"ok      {name}  ({time.time() - started:.1f}s)")
        except Exception as error:  # keep going so one bad source doesn't block the rest
            failed.append(name)
            print(f"FAILED  {name}: {type(error).__name__}: {error}")
    if "ingest.sectors" not in sys.modules:
        try:
            from ingest import sectors
            sectors.apply(con)
            print("ok      sector mapping applied")
        except ModuleNotFoundError:
            pass
    con.close()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
