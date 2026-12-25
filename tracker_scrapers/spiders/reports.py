"""Published reports, saved with the details needed to index them.

Like page_links, each site in sources.yaml is a start page plus regular
expressions. This spider adds what report collections need: a title, date and
source page on every item, more than one level of pages, and saving the web
page itself when a report has no file to download.

Per site:
    start:     page or list of pages to begin from; it can be a sitemap (XML), for sites whose own
               lists are filled by a script (optional)
    next:      pagination links on the start pages (optional)
    follow:    links to visit, applied at every level down to `depth`
    depth:     how many levels below the start page to follow (default 1)
    files:     links to save. A link to an ordinary web page is saved as .html
    skip:      links to ignore even if they match the rules above (optional)
    rewrite:   [regex, replacement] applied to links before matching (optional)
    derive:    [regex, replacement]: for each link that matches, add the address
               made from it, for pages that no page links (optional)
    name_parts: name files by this many trailing parts of their own address: 1
               is the file name alone, more is for sites that reuse file names in
               different folders. Without it, a file found below the start page
               is named <page>--<file>
    date_from: regex with a year and a month group, matched against the file
               name, for sites whose page date is not the report's (optional)
    immutable: true if the files never change once published, so that one
               already saved is not fetched again (optional)
    period:    regex whose groups number the period a page or file belongs to,
               such as a parliament and session, matched against its address.
               Files of every period but the newest one linked are final, like
               `immutable`. The start page must link all the periods (optional)
    save_page: true to save a followed page when nothing on it matches `files`
    documents: fixed list of {url, title, filename, date} to download, for
               files that no reachable page lists (optional)
    robots_blocked: true to list the files for the browser step instead of
               requesting them, as for the portals (optional)

Item fields: title (heading of the page the link was on), listed_as (how the
list page named that page), link_text, date (if known), found_on (that page's
address).

Usage:
    uv run scrapy crawl reports
    uv run scrapy crawl reports -a only=toronto_auditor_general -a dry_run=1
"""

import hashlib
import re
from pathlib import PurePosixPath
from urllib.parse import unquote, urldefrag, urlparse

import scrapy
from scrapy.http import TextResponse, XmlResponse
from w3lib.url import safe_url_string

from tracker_scrapers.base import TrackerSpider

# Windows limits a full path to 260 characters, and some report addresses are
# whole sentences.
MAX_PART = 70


def shorten(text, unique):
    """Cut long text, adding a short hash so two long names stay different."""
    if len(text) <= MAX_PART:
        return text
    return f"{text[:MAX_PART]}~{hashlib.sha1(unique.encode()).hexdigest()[:6]}"


def last_part(url):
    return PurePosixPath(unquote(urlparse(url).path)).name


def page_slug(url):
    return shorten(re.sub(r"\.html?$", "", last_part(url)), url)


def file_name(url, page_url=None, parts=1):
    """<page>--<file>, or the last `parts` parts of the address joined by --."""
    path = PurePosixPath(last_part(url))
    # A suffix is a real extension only if it is short: "3.1-title" has none.
    known = re.fullmatch(r"\.[A-Za-z0-9]{2,4}", path.suffix)
    stem, suffix = (path.stem, path.suffix.lower()) if known else (path.name, ".html")
    name = shorten(stem, url) + suffix
    if parts > 1:
        folders = PurePosixPath(unquote(urlparse(url).path)).parts[-parts:-1]
        return "--".join([*folders, name])
    return f"{page_slug(page_url)}--{name}" if page_url else name


def period_of(site, *urls):
    """The period (a tuple of numbers) that the first matching address belongs to, or None."""
    for url in urls:
        if match := re.search(site.get("period", r"(?!)"), url):
            return tuple(map(int, match.groups()))
    return None


def same_file_key(url):
    """The address without http/https and with accents escaped; pages mix both for the same file."""
    return safe_url_string(url).partition("://")[2]


def clean(parts):
    return " ".join(" ".join(parts).split())


class ReportsSpider(TrackerSpider):
    name = "reports"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.seen = set()  # (site, url) already queued for download
        self.names = {}  # (site, file name) -> url
        self.saved = {}  # site -> {url: file name} from earlier runs
        self.newest = {}  # site -> newest period linked, for sites with `period`

    async def start(self):
        for site in self.config["sites"]:
            if not self.wanted(site["name"]):
                continue
            for document in site.get("documents", []):
                yield self.report_item(site, **document)
            starts = site.get("start", [])
            for url in [starts] if isinstance(starts, str) else starts:
                yield self.page_request(url, site, level=0)

    def page_request(self, url, site, level, link_text=""):
        return scrapy.Request(
            url,
            callback=self.parse_page,
            errback=self.page_failed,
            cb_kwargs={"site": site, "level": level, "link_text": link_text},
        )

    def report_item(self, site, url, title, filename=None, **meta):
        filename = filename or file_name(url)
        stamp = site.get("date_from") and re.search(site["date_from"], filename)
        if stamp:
            meta["date"] = f"{stamp[1]}-{int(stamp[2]):02d}"
        key = same_file_key(url)
        # A file linked from several pages is named after the first one read, which
        # can be another one each time. Keep the name it already has.
        if site["name"] not in self.saved:
            records = self.recorded_files(site["name"])
            self.saved[site["name"]] = {
                same_file_key(r["url"]): PurePosixPath(r["path"]).name for r in records
            }
        filename = self.saved[site["name"]].get(key, filename)
        # Never let two addresses overwrite each other's file.
        if self.names.setdefault((site["name"], filename.lower()), key) != key:
            tag = hashlib.sha1(url.encode()).hexdigest()[:6]
            self.logger.warning("%s: %s is used twice, set name_parts", site["name"], filename)
            path = PurePosixPath(filename)
            filename = f"{path.stem}~{tag}{path.suffix}"
        meta["immutable"] = bool(meta.get("immutable") or site.get("immutable"))
        return self.listed_only(
            self.file_item(site["name"], url, filename=filename, title=title, **meta), site
        )

    def links(self, response, site):
        """Links on the page as {url: text}, without the site's menus.

        Some pages put a report's link above <main>, so everything outside the
        menus counts, and <nav> elements within <main> do too.
        """
        found = {}
        menus = "ancestor::nav or ancestor::header or ancestor::footer"
        anchors = [
            (anchor.attrib["href"], anchor.css("*::text").getall())
            for anchor in response.xpath(f"//a[@href][ancestor::main or not({menus})]")
        ]
        if isinstance(response, XmlResponse):
            anchors = [(address, []) for address in response.xpath("//*[local-name()='loc']/text()").getall()]
        for address, words in anchors:
            url = urldefrag(response.urljoin(address.strip())).url
            if not url.startswith("http"):
                continue
            if "rewrite" in site:
                url = re.sub(site["rewrite"][0], site["rewrite"][1], url)
            if site.get("skip") and re.search(site["skip"], url, re.IGNORECASE):
                continue
            text = clean(words)
            # The same file is often linked by a picture and again by words.
            found[url] = found.get(url) or text
            if "derive" in site and re.search(site["derive"][0], url):
                found.setdefault(re.sub(site["derive"][0], site["derive"][1], url), text)
        return found

    def parse_page(self, response, site, level, link_text):
        if not isinstance(response, TextResponse):
            # A "report page" link that is really a file.
            yield self.report_item(site, response.url, title=link_text)
            return

        title = clean(
            response.css("main h1 *::text, main h1::text").getall()
            or response.css("h1 *::text, h1::text").getall()
            or response.css("title::text").getall()
        )
        # A list page's own date says nothing about the reports on it.
        date = None
        if level:
            date = response.css(
                'meta[name="dcterms.issued"]::attr(content), '
                'meta[property="article:published_time"]::attr(content)'
            ).get()
        links = self.links(response, site)
        files = {u: t for u, t in links.items() if re.search(site["files"], u, re.IGNORECASE)}

        periods = [self.newest.get(site["name"]), *(period_of(site, url) for url in links)]
        self.newest[site["name"]] = newest = max(filter(None, periods), default=None)

        for url, text in files.items():
            key = (site["name"], same_file_key(url))
            if key in self.seen:
                continue
            self.seen.add(key)
            period = period_of(site, url, response.url)
            page_url = response.url if level and "name_parts" not in site else None
            yield self.report_item(
                site,
                url,
                title=title,
                listed_as=link_text,
                link_text=text,
                date=date,
                found_on=response.url,
                filename=file_name(url, page_url, parts=site.get("name_parts", 1)),
                immutable=site.get("immutable") or (period is not None and period < newest),
            )

        followed = 0
        for url, text in links.items():
            if url in files:
                continue
            if level == 0 and site.get("next") and re.search(site["next"], url):
                yield self.page_request(url, site, level=0)
            elif level < site.get("depth", 1) and site.get("follow") and re.search(site["follow"], url):
                followed += 1
                yield self.page_request(url, site, level + 1, link_text=text)

        if files or followed:
            return
        if level and site.get("save_page"):
            yield self.report_item(
                site,
                response.url,
                title=title,
                listed_as=link_text,
                date=date,
                found_on=response.url,
                filename=page_slug(response.url) + ".html",
            )
        else:
            # Either a report published without a file, or the site changed.
            self.logger.warning("%s: nothing to save on %s", site["name"], response.url)
