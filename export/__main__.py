"""Write the website's data files from the database.

    uv run python -m export                          every page, from data/tracker.duckdb
    uv run python -m export --only flags,contracts   just those pages
    uv run python -m export --db other.duckdb        another database (always opened read-only)
    uv run python -m export --out some/folder        another output folder
    cd web && npm run validate-data                  check the files against the site's types
    cd web && npm run build                          rebuild the site, which embeds the files

Safe to run again: a file is rewritten only if its figures changed, and the same
database always gives the same bytes. A source that is not loaded yet gives null
sections ("Data not loaded yet" on the site), which fill in on the next run after
it is loaded. The SQL is in export/queries/, one file per query.
"""

import argparse
import json
import sys
import time
from pathlib import Path

from export.bundles import BUNDLES
from export.common import ROOT, Database
from export.pages import LISTS, PAGES


def without_time(text):
    """A file's data, ignoring when the database was loaded."""
    data = json.loads(text)
    data.get("meta", {}).pop("generated_at", None)
    return data


def write_if_changed(path, page):
    text = json.dumps(page, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n"
    if path.exists():
        try:
            if without_time(path.read_text(encoding="utf-8")) == without_time(text):
                return "unchanged", len(text)
        except (ValueError, AttributeError):
            pass  # a damaged file is simply replaced
    temporary = path.with_suffix(".tmp")
    temporary.write_text(text, encoding="utf-8", newline="\n")
    temporary.replace(path)
    return "written", len(text)


def write_bundle(folder, pages, meta):
    """Write a folder of files (export/bundles/, or a page's LISTS) and delete the ones it no longer makes."""
    statuses, total = [], 0
    for name, page in pages.items():
        path = folder / f"{name}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        status, size = write_if_changed(path, {"meta": meta, **page})
        statuses.append(status)
        total += size
    kept = {folder / f"{name}.json" for name in pages}
    for path in folder.rglob("*.json"):
        if path not in kept:
            path.unlink()
            statuses.append("written")
    return "written" if "written" in statuses else "unchanged", total


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--db", default=str(ROOT / "data" / "tracker.duckdb"))
    parser.add_argument(
        "--only", default="", help="comma-separated page names: " + ", ".join([*PAGES, *BUNDLES])
    )
    parser.add_argument("--out", default=str(ROOT / "web" / "static" / "data"))
    args = parser.parse_args()

    wanted = [name.strip() for name in args.only.split(",") if name.strip()] or [*PAGES, *BUNDLES]
    unknown = sorted(set(wanted) - set(PAGES) - set(BUNDLES))
    if unknown:
        parser.error(f"unknown page: {', '.join(unknown)}")

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    db = Database(args.db)
    failed = []
    for name in wanted:
        started = time.time()
        try:
            if name in BUNDLES:
                page = BUNDLES[name](db)
                status, size = write_bundle(out / name, page, db.meta())
            else:
                page = {"meta": db.meta(), **PAGES[name](db)}
                status, size = write_if_changed(out / f"{name}.json", page)
                if name in LISTS:
                    lists_status, lists_size = write_bundle(out / name, LISTS[name](db), db.meta())
                    status = "written" if "written" in (status, lists_status) else status
                    size += lists_size
        except Exception as error:  # one bad page must not stop the others
            failed.append(name)
            print(f"FAILED    {name}: {type(error).__name__}: {error}", file=sys.stderr)
            continue
        empty = [key for key, value in page.items() if value is None]
        print(
            f"{status:9} {name:15} {size / 1e6:5.2f} MB {time.time() - started:5.1f}s"
            + (f"  no data for: {', '.join(empty)}" if empty else "")
        )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
