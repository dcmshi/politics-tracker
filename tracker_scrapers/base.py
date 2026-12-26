"""Shared pieces for every spider: the source list and the item shape."""

import json
from pathlib import Path

import scrapy
import yaml

from tracker_scrapers.held import is_held

ROOT = Path(__file__).resolve().parent.parent

BLOCKED = "Forbidden by robots.txt"  # Scrapy's own wording

# Files at or above this size are streamed to disk instead of being held in
# memory by Scrapy (the federal grants file alone is about 2.5 GB).
STREAM_THRESHOLD_BYTES = 200 * 1024 * 1024


def load_sources():
    with open(ROOT / "sources.yaml", encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def marked_datasets(sources, option):
    """(spider, name) of every dataset with ``<option>: true`` in sources.yaml."""
    return {
        (spider, entry["name"])
        for spider, section in sources.items()
        for entries in section.values()
        if isinstance(entries, list)
        for entry in entries
        if isinstance(entry, dict) and entry.get(option)
    }


def browser_datasets(sources):
    """(spider, name) of every dataset marked ``browser: true`` in sources.yaml."""
    return marked_datasets(sources, "browser")


def split_arg(value):
    return [part.strip() for part in str(value).split(",") if part.strip()]


class TrackerSpider(scrapy.Spider):
    """Base spider. Adds two arguments common to all spiders.

    only:    comma-separated names from sources.yaml to restrict the run to
    dry_run: any non-empty value lists what would be downloaded, without
             downloading it
    """

    def __init__(self, only="", dry_run="", **kwargs):
        super().__init__(**kwargs)
        self.only = split_arg(only)
        self.dry_run = bool(dry_run)
        self.config = load_sources().get(self.name, {})

    def option(self, name, given):
        """An on/off setting: the -a argument if one was given, else sources.yaml."""
        if given in (None, ""):
            return bool(self.config.get(name))
        return str(given).lower() not in ("0", "false", "no")

    def wanted(self, name):
        """Whether to fetch a dataset in this run. A held one (tracker_scrapers/held.py) has to be named,
        so that a normal pull does not go back to a site whose terms ask for consent first."""
        if self.only or not is_held(self.name, name):
            return not self.only or name in self.only
        self.logger.info("%s: held, so it is fetched only when named with -a only=", name)
        return False

    def page_failed(self, failure):
        """Errback of every page: count one that could not be read, whose files this run misses."""
        self.crawler.stats.inc_value("pages_failed")
        self.logger.error("Could not read %s: %s", failure.request.url, failure.value)

    def recorded_files(self, folder):
        """State records (see FileState) of the files earlier runs saved in a folder."""
        state_dir = Path(self.settings["FILES_STORE"], "_state", self.name, folder)
        return [json.loads(path.read_text(encoding="utf-8")) for path in state_dir.glob("*.json")]

    def file_item(self, subdir, url, filename=None, size=None, stream=False, **meta):
        """Describe one file to download into data/raw/<spider>/<subdir>/.

        Optional extras decide when a file already on disk is fetched again:
        last_modified: when the publisher last changed it (ISO date or time);
                       it is fetched again only when this differs
        immutable:     True for a file that will not change any more; it is
                       fetched again only if our copy dates from when it could
        expires_days:  for a file whose publisher gives no date: how old our
                       last check may be (default: the FILES_EXPIRES setting)
        min_days:      a changed file is left alone until this many days after
                       it was last fetched; for very large ones that change daily

        stream=True streams a large file whose size the page does not state.
        """
        item = {"source": self.name, "subdir": str(subdir), "url": url, **meta}
        if filename:
            item["filename"] = filename
        if size:
            item["size"] = size
        if self.dry_run:
            item["dry_run"] = True
        elif stream or (size and int(size) >= STREAM_THRESHOLD_BYTES):
            item["stream_url"] = url
        else:
            item["file_urls"] = [url]
        return item

    def listed_only(self, item, dataset):
        """The item as it is; or, if its dataset is marked ``robots_blocked``, not to be requested.

        That puts the file on the blocked list, from which the browser step takes it.
        """
        if dataset.get("robots_blocked") and not self.dry_run:
            item.pop("file_urls", None)
            item.pop("stream_url", None)
            item["not_downloaded"] = BLOCKED
            self.logger.warning("Not downloaded (%s): %s", BLOCKED, item["url"])
        return item

    def page_item(self, subdir, response, filename, **meta):
        """A page the spider has already read, to be saved as it is.

        For pages that have no address of their own because the site answers a
        form, so the file pipelines cannot ask for them again. The spider itself
        decides whether one is current, from recorded_files().
        """
        item = {"source": self.name, "subdir": str(subdir), "url": response.url, "filename": filename, **meta}
        if self.dry_run:
            return {**item, "dry_run": True}
        return {**item, "content": response.body}
