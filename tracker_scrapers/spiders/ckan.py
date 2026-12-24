"""Open-data portals for Canada, Ontario and Toronto.

All three run the CKAN catalogue software. The list of datasets to pull for
each portal is in sources.yaml under the spider's name.

Usage:
    uv run scrapy crawl toronto_open_data
    uv run scrapy crawl canada_open_data -a only=gc_infobase,travel_expenses
    uv run scrapy crawl ontario_open_data -a dry_run=1
"""

import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlparse

import scrapy

from tracker_scrapers.base import TrackerSpider
from tracker_scrapers.pipelines import BLOCKED

DEFAULT_FORMATS = ["CSV", "XLSX", "XLS", "ZIP"]
# On data.ontario.ca pages: "Last Updated: September 24, 2026".
LAST_UPDATED = re.compile(r"Last Updated: (\w+ \d+, \d{4})")
RESOURCE_ID = re.compile(r"/resource/([0-9a-f-]{36})/")


def _text(selector, query):
    """The text a CSS query finds, on one line."""
    return " ".join(" ".join(selector.css(query).getall()).split())


def _is_french_only(resource):
    language = resource.get("language")
    if isinstance(language, str):
        return language.lower().startswith("fr")
    if isinstance(language, list):
        return bool(language) and all(str(code).lower().startswith("fr") for code in language)
    return False


def _file_name(url):
    return PurePosixPath(unquote(urlparse(url).path)).name


def _in_datastore(resource):
    """Whether the portal holds the table itself (Toronto writes some flags as text)."""
    return str(resource.get("datastore_active")).lower() == "true"


def _unique_names(resources):
    """File name per resource id, for resources that share a name with another.

    Two files with one name would overwrite each other, so each of them gets
    part of its own id added. Ids do not change, so neither do the names.
    Upper and lower case count as the same because Windows treats them so.
    """
    names = {r["id"]: PurePosixPath(_file_name(r.get("url") or "")) for r in resources}
    counts = Counter(str(name).lower() for name in names.values())
    return {
        key: f"{name.stem}-{key[:8]}{name.suffix}"
        for key, name in names.items()
        if counts[str(name).lower()] > 1
    }


class CkanSpider(TrackerSpider):
    """Shared logic; the three portal spiders below only set a name."""

    async def start(self):
        base = self.config["base"]
        for dataset in self.config["datasets"]:
            if not self.wanted(dataset["name"]):
                continue
            # Dataset id -> folder. A dataset published once per year gets a
            # folder per year, so the years' files cannot overwrite each other.
            folders = {dataset["id"]: dataset["name"]}
            if "years" in dataset:
                first, last = dataset["years"]
                folders = {
                    dataset["id"].format(year=year): f"{dataset['name']}/{year}"
                    for year in range(first, last + 1)
                }
            for dataset_id, folder in folders.items():
                if self.config.get("html"):
                    url = f"{base}/dataset/{dataset_id}"
                    callback = self.parse_dataset_page
                else:
                    url = f"{base}/api/3/action/package_show?id={dataset_id}"
                    callback = self.parse_package
                yield scrapy.Request(
                    url,
                    callback=callback,
                    errback=self.page_failed,
                    cb_kwargs={"dataset": dataset, "folder": folder},
                )

    def page_failed(self, failure):
        """Count a page that could not be read: its files are missing from this run."""
        self.crawler.stats.inc_value("pages_failed")
        self.logger.error("Could not read %s: %s", failure.request.url, failure.value)

    def _accept(self, dataset, name, url, fmt):
        formats = [f.upper() for f in dataset.get("formats", DEFAULT_FORMATS)]
        pattern = dataset.get("match", "")  # an empty pattern matches everything
        return fmt.upper() in formats and any(re.search(pattern, text) for text in (name or "", url))

    def parse_package(self, response, dataset, folder):
        """Read a dataset's file list from the portal API."""
        resources = response.json()["result"]["resources"]

        # Toronto keeps each table in a queryable store and also publishes
        # CSV/JSON/XML copies named "<table>.csv" etc. The store's own export
        # is the one its robots.txt allows, so use it and skip the copies.
        stored = {r["name"] for r in resources if _in_datastore(r)}
        dump_based = any("/datastore/dump/" in (r.get("url") or "") for r in resources)
        # The copies are remade when the table changes; the table itself carries
        # no such date. So a copy's date tells whether the table has changed.
        copied_at = {r.get("name"): r.get("last_modified") for r in resources}
        unique_names = _unique_names([r for r in resources if not _is_french_only(r)])

        for resource in resources:
            name = resource.get("name") or ""
            if not isinstance(name, str):
                name = str(name)
            url = resource.get("url") or ""
            fmt = resource.get("format") or ""
            filename = unique_names.get(resource["id"])
            # The portal's date can only be trusted for files it hosts itself.
            stamp = None
            if resource.get("url_type") == "upload":
                stamp = resource.get("last_modified") or resource.get("created")

            if dump_based and "/datastore/dump/" in url:
                fmt, filename = "CSV", f"{name}.csv"
                stamp = copied_at.get(filename)
            elif dump_based and PurePosixPath(name).stem in stored:
                continue
            if not self._accept(dataset, name, url, fmt):
                continue
            if not url.startswith(("http://", "https://")):
                self.logger.warning("Skipped %s/%s: it has no usable URL", folder, name)
                continue
            if _is_french_only(resource):
                self.logger.info("Skipped %s/%s: French-only copy", folder, name)
                continue
            item = self.file_item(
                folder,
                url,
                filename=filename,
                size=resource.get("size"),
                resource_name=name,
                last_modified=stamp,
            )
            if dataset.get("robots_blocked") and not self.dry_run:
                # Requests nothing; only gets the file onto the blocked list.
                item.pop("file_urls", None)
                item.pop("stream_url", None)
                item["not_downloaded"] = BLOCKED
                self.logger.warning("Not downloaded (%s): %s", BLOCKED, url)
            yield item

    def parse_dataset_page(self, response, dataset, folder):
        """Find a dataset's files from its web pages (no API).

        The dataset page gives each file's format, language and date. The
        download link is only on the file's own page, which is visited unless
        an earlier run already recorded the link and the date is the same.
        """
        entries = response.css("li.resource-item")
        if not entries:
            self.logger.warning("No files listed on %s", response.url)
        known = self._recorded_files(folder)
        for entry in entries:
            title = _text(entry, ".resource-item-title::text")
            fmt = entry.css("::attr(data-format)").get("")
            url = response.urljoin(entry.css('a[href*="/resource/"]::attr(href)').get(""))
            if not self._accept(dataset, title, url, fmt):
                continue
            if _text(entry, ".resource-info .label::text").lower() == "french":
                self.logger.info("Skipped %s/%s: French copy", folder, title)
                continue
            details = {"resource_name": title}
            updated = LAST_UPDATED.search(_text(entry, ".details::text"))
            if updated:
                stamp = datetime.strptime(updated[1], "%B %d, %Y").date().isoformat()
                details["last_modified"] = stamp
            record = known.get(entry.attrib.get("data-id"))
            if record and updated and record["stamp"] == stamp:
                yield self.file_item(folder, record["url"], **details)
            else:
                yield scrapy.Request(
                    url,
                    callback=self.parse_resource_page,
                    errback=self.page_failed,
                    cb_kwargs={"folder": folder, "details": details, "fmt": fmt},
                )

    def _recorded_files(self, folder):
        """Resource id -> state record, for the files earlier runs saved here."""
        state_dir = Path(self.settings["FILES_STORE"], "_state", self.name, folder)
        found = {}
        for path in state_dir.glob("*.json"):
            record = json.loads(path.read_text(encoding="utf-8"))
            resource = RESOURCE_ID.search(record["url"])
            if resource:
                found[resource[1]] = record
        return found

    def parse_resource_page(self, response, folder, details, fmt):
        """Find the download link; a few files are on another Ontario site."""
        for href in response.css("a::attr(href)").getall():
            url = response.urljoin(href)
            path = urlparse(url).path.lower()
            if "/download/" in path or path.endswith(f".{fmt.lower()}"):
                yield self.file_item(folder, url, **details)
                return
        self.logger.warning(
            "Skipped %s/%s: no download link on %s", folder, details["resource_name"], response.url
        )


class CanadaOpenDataSpider(CkanSpider):
    name = "canada_open_data"


class OntarioOpenDataSpider(CkanSpider):
    name = "ontario_open_data"
    # Under a long crawl the portal answers about one request in eight with a
    # passing "502 Bad Gateway".
    custom_settings = {"RETRY_TIMES": 8}


class TorontoOpenDataSpider(CkanSpider):
    name = "toronto_open_data"
