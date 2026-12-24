"""Download files with a real browser (Playwright), for links Scrapy won't take.

Toronto's open-data portal lists its spreadsheet files through its API but its
robots.txt disallows the download path, so the spiders (which obey robots.txt)
skip them. The project owner decided those public files should be fetched with
a browser instead. This script does only that: it takes a list of links and
saves each file where the spider would have put it.

The list is a JSON array of {"spider", "subdir", "name", "url"}.

Usage:
    uv run python -m tracker_scrapers.browser_fetch data/raw/_blocked/toronto_open_data.json
    uv run python -m tracker_scrapers.browser_fetch <list.json> --force   # re-download existing files
"""

import argparse
import json
import sys
import time
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlparse

from playwright.sync_api import Error, sync_playwright

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
PAUSE_SECONDS = 1.0  # one file at a time, with a pause, like the spiders


def target(entry):
    name = PurePosixPath(unquote(urlparse(entry["url"]).path)).name
    return RAW_DIR / entry["spider"] / entry["subdir"] / name


def fetch(page, url, path):
    """Open a download link in the browser and save what it delivers."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with page.expect_download(timeout=180_000) as pending:
        try:
            page.goto(url)
        except Error:
            # Navigating to a file link "fails" because it becomes a download.
            pass
    pending.value.save_as(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("list_file")
    parser.add_argument("--force", action="store_true", help="re-download files already on disk")
    args = parser.parse_args()

    entries = json.loads(Path(args.list_file).read_text(encoding="utf-8"))
    failed = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_context(accept_downloads=True).new_page()
        for entry in entries:
            path = target(entry)
            label = f"{entry['subdir']}/{path.name}"
            if path.exists() and path.stat().st_size > 0 and not args.force:
                print(f"have     {label}")
                continue
            try:
                fetch(page, entry["url"], path)
                print(f"saved    {label}  ({path.stat().st_size:,} bytes)")
            except Exception as error:
                failed.append(label)
                print(f"FAILED   {label}: {type(error).__name__}: {str(error).splitlines()[0]}")
            time.sleep(PAUSE_SECONDS)
        browser.close()
    print(f"{len(entries) - len(failed)} of {len(entries)} files present; {len(failed)} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
