"""Record files that a person saved, for sites that let no program have them.

Some sites answer every script, and the browser step too, with a check for robots. We do not try to get
around one. When the project owner decides to save the files of such a dataset by hand, it is marked
``by_hand: true`` in sources.yaml: the spider lists its files in data/raw/_blocked/<spider>.json without
asking for them, and the browser step leaves them alone.

This script says which of them are still to be saved, from what address and where. It records those that
are there as a download would be (address, size, checksum, and the day they were saved: see FileState in
pipelines.py), so that the loaders and the inventory treat them like any other file. It asks no site for
anything.

Usage:
    uv run python -m tracker_scrapers.by_hand
"""

import sys
from datetime import UTC, datetime

from scrapy.settings import Settings

from tracker_scrapers.base import ROOT, load_sources, marked_datasets
from tracker_scrapers.browser_fetch import is_opted_in, listed_files
from tracker_scrapers.pipelines import FileState, file_sha256, problem_with, target_path


def look(item, state):
    """Record one file if it is there: (missing, wrong or saved; what to tell about it)."""
    relative = target_path(item, item["url"])
    path = state.store / relative
    if not path.exists():
        return "missing", f"“{item.get('name') or path.name}”, {item['url']}"
    if problem := problem_with(path, relative):
        return "wrong", problem
    stat, record = path.stat(), state.load(relative)
    day = datetime.fromtimestamp(stat.st_mtime, UTC).isoformat()
    if (record.get("size"), record.get("fetched_at"), record.get("url")) != (stat.st_size, day, item["url"]):
        state.save(relative, item, item["url"], {}, stat.st_size, file_sha256(path))
    return "saved", f"on {day[:10]}"


def strangers(items, state):
    """Files beside the listed ones, such as "data (1).zip", which browsers write when a name is taken."""
    listed = {state.store / target_path(item, item["url"]) for item in items}
    return sorted(
        path
        for folder in {path.parent for path in listed}
        if folder.exists()
        for path in folder.iterdir()
        if path.is_file() and path not in listed
    )


def check(items, state):
    """Print where each file stands. Returns how many are there but cannot be used."""
    wrong = 0
    for item in items:
        path = state.store / target_path(item, item["url"])
        outcome, remark = look(item, state)
        wrong += outcome == "wrong"
        if outcome == "missing":
            print(f"to save  {remark}\n         as {path}")
        else:
            print(f"{outcome:<7}  {path}: {remark}")
    for path in strangers(items, state):
        wrong += 1
        print(f"wrong    {path}: not the name of a listed file; give it that name or remove it")
    return wrong


def main():
    settings = Settings()
    settings.setmodule("tracker_scrapers.settings")
    state = FileState(ROOT / settings["FILES_STORE"], settings)
    marked = marked_datasets(load_sources(), "by_hand")
    items = [item for item in listed_files(state.store) if is_opted_in(item, marked)]
    for spider, name in sorted(marked - {(item["source"], item["subdir"].split("/")[0]) for item in items}):
        print(f"unknown  {spider}/{name}: not listed yet; run  uv run scrapy crawl {spider} -a only={name}")
    return 1 if check(items, state) else 0


if __name__ == "__main__":
    sys.exit(main())
