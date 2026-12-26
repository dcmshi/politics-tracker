"""Download files with a real browser (Playwright), for links Scrapy won't take.

The spiders obey robots.txt, and list the files it keeps from them in
data/raw/_blocked/<spider>.json. This script fetches the listed files whose
dataset is marked ``browser: true`` in sources.yaml, which the project owner
decides per dataset; it leaves the others alone. Those marked ``by_hand: true`` are
for a person to save (see by_hand.py).

Files are saved where the spider would have put them, and as with the spiders a
file is fetched again only when its publisher has changed it (see FileState in
pipelines.py). Delete a file to fetch it again regardless.

Usage:
    uv run python -m tracker_scrapers.browser_fetch                          # every list
    uv run python -m tracker_scrapers.browser_fetch toronto_open_data        # one spider's
"""

import argparse
import json
import sys
import time
from collections import Counter
from contextlib import contextmanager

from playwright.sync_api import Error, sync_playwright
from scrapy.settings import Settings

from tracker_scrapers.base import ROOT, browser_datasets, load_sources, marked_datasets
from tracker_scrapers.pipelines import FileState, target_path

PAUSE_SECONDS = 1.0  # one file at a time, with a pause, like the spiders


def listed_files(store, spiders=()):
    """The blocked files as spider items, from every list or the named spiders'."""
    return [
        {**entry, "source": entry["spider"]}
        for path in sorted((store / "_blocked").glob("*.json"))
        if not spiders or path.stem in spiders
        for entry in json.loads(path.read_text(encoding="utf-8"))
    ]


def is_opted_in(item, datasets):
    """Whether the item's dataset is in ``datasets``. A yearly one has a folder per year."""
    return (item["source"], item["subdir"].split("/")[0]) in datasets


@contextmanager
def browser_download():
    """A function that saves what an address delivers to a path: a file, or a page as HTML."""
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_context(accept_downloads=True).new_page()

        def save_page(url, path):
            response = page.goto(url)
            if response is None or not response.ok:
                raise OSError(f"the site answered HTTP {response.status if response else 'nothing'}")
            path.write_bytes(response.body())

        def download(url, path):
            # Only a page is saved as .html (followed by .part until it is whole).
            if ".html" in path.suffixes:
                save_page(url, path)
                return
            with page.expect_download(timeout=180_000) as pending:
                try:
                    page.goto(url)
                except Error as error:
                    # Opening a file link "fails" because it becomes a download.
                    if not any(sign in error.message for sign in ("Download is starting", "ERR_ABORTED")):
                        raise
                else:
                    # A page in place of the file: a refusal, or the publisher moved it.
                    raise OSError(f"the site showed a web page instead of the file: {page.title()!r}")
            pending.value.save_as(path)

        yield download
        browser.close()


def fetch_all(items, state, download, pause=PAUSE_SECONDS):
    """Fetch the items that are new or changed; returns how many had each outcome."""
    counts = Counter()
    for item in items:
        url = item["url"]
        relative = target_path(item, url)
        # The headers it may return are not needed: a browser sends its own.
        if state.request_headers(item, url, relative) is None:
            counts["unchanged"] += 1
            continue
        path = state.store / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        partial = path.with_name(path.name + ".part")
        try:
            download(url, partial)
            result = state.store_download(partial, relative, item, url, {})
        except (OSError, Error) as error:
            counts["failed"] += 1
            print(f"FAILED   {relative}: {str(error).splitlines()[0]}")
        else:
            outcome = "unchanged" if result["status"] == "uptodate" else "downloaded"
            counts[outcome] += 1
            print(f"{outcome}  {relative}  ({path.stat().st_size:,} bytes)")
        time.sleep(pause)
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("spiders", nargs="*", help="spiders whose blocked files to fetch (default: all)")
    args = parser.parse_args()

    settings = Settings()
    settings.setmodule("tracker_scrapers.settings")
    state = FileState(ROOT / settings["FILES_STORE"], settings)
    approved = browser_datasets(load_sources())
    items = listed_files(state.store, args.spiders)
    wanted = [item for item in items if is_opted_in(item, approved)]
    known = approved | marked_datasets(load_sources(), "by_hand")
    left = Counter(f"{item['source']}/{item['subdir']}" for item in items if not is_opted_in(item, known))
    for dataset, count in sorted(left.items()):
        print(f"not fetched  {dataset}: {count} files, no browser: true in sources.yaml")

    with browser_download() as download:
        counts = fetch_all(wanted, state, download)
    print(", ".join(f"{counts[key]} {key}" for key in ("downloaded", "unchanged", "failed")))
    return 1 if counts["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
