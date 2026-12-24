"""Ontario public sector salary disclosure ("Sunshine List"), 2021 onward.

The yearly pages on ontario.ca build their download links in the browser from
one manifest file, which maps year -> file kind -> language -> format -> path.
The paths contain a random id and a release date, so they cannot be guessed;
this spider reads the manifest and downloads what it lists.

Years 1996-2020 are separate datasets on data.ontario.ca and are not handled
here.

Usage:
    uv run scrapy crawl ontario_sunshine
    uv run scrapy crawl ontario_sunshine -a years=2025 -a kinds=Compendium
    uv run scrapy crawl ontario_sunshine -a formats=csv,json -a langs=en,fr
"""

import json

import scrapy

MANIFEST_URL = (
    "https://www.ontario.ca/public-sector-salary-disclosure_artifacts/pssdfiles.json"
)


def _split(value):
    return [part.strip() for part in value.split(",") if part.strip()]


class OntarioSunshineSpider(scrapy.Spider):
    name = "ontario_sunshine"
    allowed_domains = ["www.ontario.ca"]
    start_urls = [MANIFEST_URL]

    def __init__(self, years="", kinds="", langs="en", formats="csv", **kwargs):
        """All arguments are comma-separated; empty means "everything listed".

        kinds are the manifest's own names: Compendium (the salary list),
        NoSalary (organizations with nothing to disclose), Addendum (later
        corrections to a year's list).
        """
        super().__init__(**kwargs)
        self.years = _split(years)
        self.kinds = _split(kinds)
        self.langs = _split(langs)
        self.formats = _split(formats)

    def parse(self, response):
        # The manifest may start with a byte-order mark, which json rejects.
        manifest = json.loads(response.body.decode("utf-8-sig"))

        for year in self.years:
            if year not in manifest:
                self.logger.warning("Year %s is not in the manifest", year)

        for year, by_kind in sorted(manifest.items()):
            if self.years and year not in self.years:
                continue
            for kind, by_lang in by_kind.items():
                if self.kinds and kind not in self.kinds:
                    continue
                for lang in self.langs:
                    by_format = by_lang.get(lang, {})
                    for fmt in self.formats:
                        path = by_format.get(fmt)
                        if not path:
                            self.logger.warning(
                                "No %s file listed for %s %s %s", fmt, year, kind, lang
                            )
                            continue
                        yield {
                            "source": self.name,
                            "subdir": year,
                            "year": year,
                            "kind": kind,
                            "lang": lang,
                            "format": fmt,
                            "file_urls": [response.urljoin(path)],
                        }
