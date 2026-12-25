"""Write the website's data files from the database.

    uv run python -m export                          every page, from data/tracker.duckdb
    uv run python -m export --only flags,contracts   just those pages
    uv run python -m export --db other.duckdb        another database (always opened read-only)
    uv run python -m export --out some/folder        another folder in place of web/static
    cd web && npm run validate-data                  check the files against the site's types
    cd web && npm run build                          rebuild the site, which embeds the files

Safe to run again: a file is rewritten only if its figures changed, and the same
database always gives the same bytes. A source that is not loaded yet gives null
sections ("Data not loaded yet" on the site), which fill in on the next run after
it is loaded. The SQL is in export/queries/, one file per query.

Each run ends by writing what programs read, from the data files: the catalogue
(data/index.json), summaries/, llms.txt, llms-full.txt, sitemap.xml and robots.txt. See export/access.py.
"""

import argparse
import json
import sys
import time
from pathlib import Path

from export.access import publish
from export.common import ROOT, Database
from export.pages import LISTS, PAGES


def without_time(text):
    """A file's data, ignoring when the database was loaded."""
    data = json.loads(text)
    data.get("meta", {}).pop("generated_at", None)
    return data


def write_if_changed(path, page):
    """Write a data file, or a text file as it is."""
    is_data = not isinstance(page, str)
    text = (
        json.dumps(page, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n"
        if is_data
        else page
    )
    if path.exists():
        try:
            compared = without_time if is_data else str
            if compared(path.read_text(encoding="utf-8")) == compared(text):
                return "unchanged", len(text)
        except (ValueError, AttributeError):
            pass  # a damaged file is simply replaced
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(text, encoding="utf-8", newline="\n")
    temporary.replace(path)
    return "written", len(text)


def write_folder(folder, pages, meta):
    """Write a page's LISTS and delete the files it no longer makes."""
    statuses, total = [], 0
    for name, page in pages.items():
        path = folder / f"{name}.json"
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
    parser.add_argument("--only", default="", help="comma-separated page names: " + ", ".join(PAGES))
    parser.add_argument("--out", default=str(ROOT / "web" / "static"))
    args = parser.parse_args()

    wanted = [name.strip() for name in args.only.split(",") if name.strip()] or list(PAGES)
    unknown = sorted(set(wanted) - set(PAGES))
    if unknown:
        parser.error(f"unknown page: {', '.join(unknown)}")

    out = Path(args.out) / "data"
    db = Database(args.db)
    failed = []
    for name in wanted:
        started = time.time()
        try:
            page = {"meta": db.meta(), **PAGES[name](db)}
            status, size = write_if_changed(out / f"{name}.json", page)
            if name in LISTS:
                lists_status, lists_size = write_folder(out / name, LISTS[name](db), db.meta())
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
    print(
        f"{publish(out.parent, lambda path, content: write_if_changed(path, content)[0]):9} files for programs"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
