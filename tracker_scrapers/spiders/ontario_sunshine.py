"""Ontario public sector salary disclosure ("Sunshine List"), 2021 onward.

The yearly pages on ontario.ca build their download links in the browser from
one manifest file, which maps year -> file kind -> language -> format -> path.
The paths contain a random id and a release date, so they cannot be guessed;
this spider reads the manifest and downloads what it lists.

If a file is not listed in the requested format, the next format that is
listed is taken instead, with a warning (the 2021 French salary list has no
CSV, only JSON and ODS).

A corrected release has a new date in its file name and is saved beside the
old one; the spider warns so the old file can be removed before loading.

Years 1996-2020 are separate datasets on data.ontario.ca and are not handled
here.

Usage:
    uv run scrapy crawl ontario_sunshine
    uv run scrapy crawl ontario_sunshine -a years=2025 -a kinds=Compendium
    uv run scrapy crawl ontario_sunshine -a only=2024,2025
    uv run scrapy crawl ontario_sunshine -a formats=csv,json -a langs=en,fr
"""

import json
import re
from pathlib import Path, PurePosixPath
from urllib.parse import unquote

from tracker_scrapers.base import TrackerSpider, split_arg

MANIFEST_URL = "https://www.ontario.ca/public-sector-salary-disclosure_artifacts/pssdfiles.json"
KINDS = ["Compendium", "NoSalary", "Addendum"]
FALLBACK_FORMATS = ["csv", "json", "ods"]
RELEASE_DATE = re.compile(r"\d{4}-\d{2}-\d{2}(?=\.\w+$)")


class OntarioSunshineSpider(TrackerSpider):
    name = "ontario_sunshine"
    allowed_domains = ["www.ontario.ca"]
    start_urls = [MANIFEST_URL]

    def __init__(self, years="", kinds="", langs="en", formats="csv", **kwargs):
        """All arguments are comma-separated; empty means "everything listed".

        years does the same as only=, which every other spider takes.
        kinds are the manifest's own names: Compendium (the salary list),
        NoSalary (organizations with nothing to disclose), Addendum (later
        corrections to a year's list).
        """
        super().__init__(**kwargs)
        self.only += split_arg(years)
        self.kinds = split_arg(kinds)
        self.langs = split_arg(langs)
        self.formats = split_arg(formats)

    # Scrapy declares parse as an attribute that can be reassigned; ty wants a method to allow that too.
    def parse(self, response):  # ty: ignore[incompatible-mutable-override]
        # The manifest may start with a byte-order mark, which json rejects.
        manifest = json.loads(response.body.decode("utf-8-sig"))

        for year in self.only:
            if year not in manifest:
                self.logger.warning("Year %s is not in the manifest", year)

        for year, by_kind in sorted(manifest.items()):
            if not self.wanted(year):
                continue
            # Kinds the manifest adds later are taken too.
            for kind in KINDS + sorted(set(by_kind) - set(KINDS)):
                if self.kinds and kind not in self.kinds:
                    continue
                if kind not in by_kind:
                    # Normal for the newest year: its addendum comes out later.
                    self.logger.warning("No %s listed for %s", kind, year)
                    continue
                for lang in self.langs:
                    yield from self.files_for(response, year, kind, lang, by_kind[kind].get(lang, {}))

    def files_for(self, response, year, kind, lang, by_format):
        chosen = []
        for wanted in self.formats:
            fmt = wanted
            if not by_format.get(wanted):
                fmt = next((f for f in FALLBACK_FORMATS if by_format.get(f)), None)
                self.logger.warning(
                    "No %s file listed for %s %s %s; taking %s instead",
                    wanted,
                    year,
                    kind,
                    lang,
                    fmt or "nothing",
                )
            if fmt and fmt not in chosen:
                chosen.append(fmt)
        for fmt in chosen:
            path = by_format[fmt]
            self.warn_superseded(year, PurePosixPath(unquote(path)).name)
            yield self.file_item(year, response.urljoin(path), year=year, kind=kind, lang=lang, format=fmt)

    def warn_superseded(self, year, name):
        """Warn about files on disk that differ from this one only by date."""
        folder = Path(self.settings["FILES_STORE"]) / self.name / year
        for old in folder.glob(RELEASE_DATE.sub("*", name)):
            if old.name != name:
                self.logger.warning("%s replaces %s; remove the old file", name, old)
