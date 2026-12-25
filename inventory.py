"""Write an inventory of every downloaded source file to inventory/.

The raw files themselves are too large to commit (several GB), so this records
what they are instead: where each file came from, its size, checksum and when
it was fetched. Anyone can re-create the files with the spiders and compare.

    uv run python inventory.py

Outputs:
    inventory/files.csv    one row per file under data/raw/
    inventory/held.csv     the same for held files: their publishers have not agreed to any reuse
                           (see tracker_scrapers/held.py), so nothing on the site comes from them
    inventory/sources.csv  one row per source folder (file count, total size, and whether it is held)

Checksums are cached between runs (by path, size and modification time), so
only new or changed files are read again.
"""

import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path

from tracker_scrapers.held import is_held

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "inventory"
CACHE = RAW / "_state" / "_inventory_cache.json"
BOOKKEEPING = {"_logs", "_pulls", "_state", "_blocked"}


def known_urls():
    """Map each saved file (path relative to data/raw) to the URL it came from."""
    urls, fetched = {}, {}
    # Per-file state written by the download pipelines.
    for record in (RAW / "_state").rglob("*.json"):
        if record.name.startswith("_"):
            continue
        state = json.loads(record.read_text(encoding="utf-8"))
        if state.get("path") and state.get("url"):
            urls[state["path"]] = state["url"]
            fetched[state["path"]] = state.get("fetched_at", "")
    # Per-run logs: older runs predate the state files.
    for log in sorted((RAW / "_pulls").glob("*.jsonl")):
        for line in log.read_text(encoding="utf-8").splitlines():
            for saved in json.loads(line).get("files") or []:
                if saved.get("path") and saved.get("url"):
                    urls.setdefault(saved["path"], saved["url"])
    return urls, fetched


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(4 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_table(path, rows, columns):
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    urls, fetched = known_urls()
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    rows, new_cache = [], {}
    for path in sorted(RAW.rglob("*")):
        relative = path.relative_to(RAW).as_posix()
        if (
            not path.is_file()
            or relative.split("/")[0] in BOOKKEEPING
            or path.name.endswith((".meta.json", ".part"))
        ):
            continue
        stat = path.stat()
        key = f"{stat.st_size}|{stat.st_mtime_ns}"
        cached = cache.get(relative)
        checksum = cached["sha256"] if cached and cached["key"] == key else sha256(path)
        new_cache[relative] = {"key": key, "sha256": checksum}
        parts = relative.split("/")
        rows.append(
            {
                "spider": parts[0],
                "source": parts[1] if len(parts) > 2 else "",
                "file": "/".join(parts[2:]) if len(parts) > 2 else parts[-1],
                "url": urls.get(relative, ""),
                "bytes": stat.st_size,
                "sha256": checksum,
                "fetched_at": fetched.get(relative, ""),
            }
        )

    OUT.mkdir(exist_ok=True)
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(new_cache), encoding="utf-8")
    tables = {"files.csv": [], "held.csv": []}
    for row in rows:
        tables["held.csv" if is_held(row["spider"], row["source"]) else "files.csv"].append(row)
    for name, found in tables.items():
        write_table(OUT / name, found, list(rows[0]))

    totals = defaultdict(lambda: [0, 0, 0])
    for row in rows:
        entry = totals[(row["spider"], row["source"])]
        entry[0] += 1
        entry[1] += row["bytes"]
        entry[2] += 1 if row["url"] else 0
    with open(OUT / "sources.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["spider", "source", "files", "bytes", "files_with_known_url", "held"])
        for (spider, source), (count, size, with_url) in sorted(totals.items()):
            writer.writerow([spider, source, count, size, with_url, "yes" if is_held(spider, source) else ""])
    total_bytes = sum(row["bytes"] for row in rows)
    print(
        f"{len(rows):,} files, {total_bytes / 1e9:.2f} GB, "
        f"{sum(1 for row in rows if row['url']):,} with a known source URL, {len(tables['held.csv']):,} held"
    )


if __name__ == "__main__":
    main()
