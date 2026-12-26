"""Pipelines that save downloaded source files under readable paths.

Pulls are incremental: a file is downloaded again only when its publisher has
changed it. FileState below decides that, for both pipelines and for the
browser downloads (browser_fetch.py). Files a person saves are recorded there too
(by_hand.py).
"""

import hashlib
import json
import logging
import re
import time
from collections import Counter
from datetime import UTC, datetime
from email.utils import formatdate
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urljoin, urlparse

import requests
from protego import Protego
from scrapy.pipelines.files import FilesPipeline
from scrapy.pipelines.media import FileException
from scrapy.utils.defer import maybe_deferred_to_future
from twisted.internet.threads import deferToThread

from tracker_scrapers.base import BLOCKED

logger = logging.getLogger(__name__)

# Characters Windows does not allow in a file name, and names it reserves.
UNSAFE_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
RESERVED_NAMES = re.compile(r"(con|prn|aux|nul|com\d|lpt\d)(\.|$)", re.IGNORECASE)

# Reason given for a "PDF" that is really a web page, as firewalls send.
NOT_A_PDF = "the site sent something other than a PDF"
NOT_THE_FILE = "the site sent something other than the file"  # the same for data files

# After this many web pages in a row in place of files, a host's firewall has
# stopped us, and nothing more is requested from it in the same run.
FIREWALL_LIMIT = 3
STOPPED = "not requested: the site had begun to refuse files"


def safe_name(name):
    """The same file name with anything Windows cannot store replaced."""
    name = UNSAFE_CHARS.sub("_", name).strip().rstrip(".")
    if RESERVED_NAMES.match(name):
        name = f"_{name}"
    return name or "unnamed"


def target_path(item, url):
    """<source>/<subdir>/<file name>, using the item's filename if it set one."""
    name = item.get("filename") or PurePosixPath(unquote(urlparse(url).path)).name
    return f"{item['source']}/{item['subdir']}/{safe_name(name)}"


def file_sha256(path):
    with open(path, "rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def wrong_kind(relative, start):
    """Why the first bytes of a download cannot be the file its name says, or None if they can.

    Sites answer "200 OK" with a page that says no, and a saved page would replace good data.
    """
    kind = PurePosixPath(relative.lower()).suffix
    if kind == ".pdf":
        return None if b"%PDF" in start[:1024] else NOT_A_PDF
    if kind in (".zip", ".xlsx"):
        return None if start.startswith(b"PK") else NOT_THE_FILE
    if kind in (".csv", ".json", ".xls", ".xml"):
        text = start[:1024].removeprefix(b"\xef\xbb\xbf").lstrip().lower()
        return NOT_THE_FILE if text.startswith((b"<!doctype html", b"<html")) else None
    return None


def problem_with(path, relative):
    """Why a file on disk cannot be the one its name (``relative``) says, or None if it can."""
    with open(path, "rb") as handle:
        start = handle.read(1024)
    return wrong_kind(relative, start) if start else "the file is empty"


class FileState:
    """What is known about each file on disk, to tell whether it is current.

    One small JSON record per file, at data/raw/_state/<path of the file>.json.
    Deleting a file, or editing its record's stamp, makes the next run fetch it.
    """

    def __init__(self, store, settings):
        self.store = Path(store)
        self.expires_days = settings.getint("FILES_EXPIRES")
        self.unreliable_hosts = set(settings.getlist("UNRELIABLE_VALIDATOR_HOSTS"))

    def _record_path(self, relative):
        return self.store / "_state" / f"{relative}.json"

    def load(self, relative):
        record_path = self._record_path(relative)
        if record_path.exists():
            return json.loads(record_path.read_text(encoding="utf-8"))
        return {}

    def save(self, relative, item, url, headers, size, sha256):
        """Record a file. ``headers`` are the response's, as a plain dict."""
        saved_at = (self.store / relative).stat().st_mtime
        record = {
            "url": url,
            "path": relative,
            "stamp": item.get("last_modified"),
            # False if the file could still change when it was fetched.
            "final": bool(item.get("immutable")),
            "etag": headers.get("ETag"),
            "last_modified_header": headers.get("Last-Modified"),
            "size": size,
            "sha256": sha256,
            "fetched_at": datetime.fromtimestamp(saved_at, UTC).isoformat(),
            "checked_at": datetime.now(UTC).isoformat(),
        }
        return self._write(relative, record)

    def _write(self, relative, record):
        record_path = self._record_path(relative)
        record_path.parent.mkdir(parents=True, exist_ok=True)
        partial = record_path.with_name(record_path.name + ".part")
        partial.write_text(json.dumps(record, indent=2), encoding="utf-8")
        partial.replace(record_path)
        return record

    def confirm(self, relative):
        """Note that the site just said the file on disk is still current."""
        record = self.load(relative)
        if record:
            self._write(relative, {**record, "checked_at": datetime.now(UTC).isoformat()})

    def same_content(self, relative, size, sha256):
        """Whether the file on disk is identical to one just downloaded.

        Then it is left alone: a new modification time would make the loaders
        read it again for nothing.
        """
        path = self.store / relative
        return path.exists() and path.stat().st_size == size and file_sha256(path) == sha256

    def store_download(self, partial, relative, item, url, headers):
        """Move a finished download into place and record it.

        Returns the entry for the pull log. Raises OSError, and removes the
        download, if it is empty or a web page sent in place of the file.
        """
        path = self.store / relative
        if problem := problem_with(partial, relative):
            partial.unlink()
            raise OSError(problem)
        size, sha256 = partial.stat().st_size, file_sha256(partial)
        same = self.same_content(relative, size, sha256)
        if same:
            partial.unlink()
        else:
            partial.replace(path)
        self.save(relative, item, url, headers, size, sha256)
        if same:
            return {"url": url, "path": relative, "status": "uptodate"}
        return {"url": url, "path": relative, "status": "downloaded", "size": size, "sha256": sha256}

    @staticmethod
    def _too_soon(min_days, record):
        """Whether a file with a ``min_days`` was last fetched or checked less than that long ago."""
        last = record.get("checked_at") or record.get("fetched_at")
        return bool(min_days and last) and (
            time.time() - datetime.fromisoformat(last).timestamp() < min_days * 86400
        )

    def request_headers(self, item, url, relative):
        """None if the file on disk is current, else headers for fetching it.

        Headers are empty for a plain download. Otherwise they ask the site to
        answer "304 Not Modified" if the file is still the one we have.
        """
        path = self.store / relative
        if not path.exists():
            return {}
        record = self.load(relative)
        # A different size means a write was cut short.
        if record and (record["url"] != url or record["size"] != path.stat().st_size):
            return {}
        if self._too_soon(item.get("min_days"), record):
            return None
        if item.get("immutable"):
            # A copy saved while the file could still change (the newest quarter,
            # an open session) is fetched one last time.
            return None if record.get("final", True) else {}

        stamp = item.get("last_modified")
        if stamp and record.get("stamp"):
            return None if record["stamp"] == stamp else {}
        if stamp:
            # No stamp on record: the file is current if saved after the change.
            published = datetime.fromisoformat(stamp)
            if published.tzinfo is None:  # the portals give UTC without saying so
                published = published.replace(tzinfo=UTC)
            if published.timestamp() > path.stat().st_mtime:
                return {}
            self.save(relative, item, url, {}, path.stat().st_size, file_sha256(path))
            return None

        reliable = urlparse(url).netloc not in self.unreliable_hosts
        validators = {}
        if record.get("etag"):
            validators["If-None-Match"] = record["etag"]
        if record.get("last_modified_header"):
            validators["If-Modified-Since"] = record["last_modified_header"]
        if validators and reliable:
            return validators

        # Nothing to compare with, so go by age. Even then the site may be able
        # to say that the file has not changed since it was last checked.
        checked_at = path.stat().st_mtime
        if record.get("checked_at"):
            checked_at = datetime.fromisoformat(record["checked_at"]).timestamp()
        if time.time() - checked_at < item.get("expires_days", self.expires_days) * 86400:
            return None
        return {"If-Modified-Since": formatdate(checked_at, usegmt=True)} if reliable else {}


class RawFilesPipeline(FilesPipeline):
    """Normal-sized files, downloaded by Scrapy itself.

    Scrapy's default names files by URL hash, which is unreadable; this keeps
    the publisher's file name instead. Each file that was not downloaded gets
    one log line, and a ``not_downloaded`` reason in the pull log.
    """

    def __init__(self, store_uri, *args, crawler, **kwargs):
        super().__init__(store_uri, *args, crawler=crawler, **kwargs)
        self.state = FileState(store_uri, crawler.settings)
        self.refusals = Counter()  # host -> web pages sent in place of files, in a row

    def media_to_download(self, request, info, *, item=None):
        relative = self.file_path(request, info=info, item=item)
        headers = self.state.request_headers(item, request.url, relative)
        if headers is None:
            return self._unchanged(request, relative)
        if self.refusals[urlparse(request.url).netloc] >= FIREWALL_LIMIT:
            raise FileException(STOPPED)
        request.headers.update(headers)
        return None  # None means "download it"

    async def media_downloaded(self, response, request, info, *, item=None):
        relative = self.file_path(request, info=info, item=item)
        if response.status == 304:
            self.state.confirm(relative)
            return self._unchanged(request, relative)
        host = urlparse(request.url).netloc
        problem = wrong_kind(relative, response.body) if response.status == 200 and response.body else None
        if problem:
            self.refusals[host] += 1
            raise FileException(problem)
        if response.status == 200:
            del self.refusals[host]
        size, sha256 = len(response.body), hashlib.sha256(response.body).hexdigest()
        if response.status == 200 and self.state.same_content(relative, size, sha256):
            result = self._unchanged(request, relative)
        else:
            result = await super().media_downloaded(response, request, info, item=item)
        headers = {
            name: response.headers[name].decode("latin-1")
            for name in ("ETag", "Last-Modified")
            if name in response.headers
        }
        self.state.save(relative, item, request.url, headers, size, sha256)
        return result

    def _unchanged(self, request, relative):
        self.inc_stats("uptodate")
        return {"url": request.url, "path": relative, "status": "uptodate"}

    def item_completed(self, results, item, info):
        item = super().item_completed(results, item, info)
        for ok, value in results:
            if not ok:
                reason = str(value.value) or "download failed, see the error above"
                item["not_downloaded"] = reason
                logger.warning("Not downloaded (%s): %s", reason, item.get("url"))
        return item

    def file_path(self, request, response=None, info=None, *, item=None):
        return target_path(item, request.url)


class StreamFilesPipeline:
    """Very large files, written to disk as they arrive.

    Scrapy holds each response in memory, which does not work for multi-GB
    files. Items carrying ``stream_url`` are fetched here in a worker thread.
    """

    def __init__(self, settings):
        self.store = Path(settings["FILES_STORE"])
        self.user_agent = settings["USER_AGENT"]
        self.obey_robots = settings.getbool("ROBOTSTXT_OBEY")
        self.state = FileState(self.store, settings)

    @classmethod
    def from_crawler(cls, crawler):
        return cls(crawler.settings)

    async def process_item(self, item, spider=None):
        if item.get("stream_url"):
            item["files"] = []
            try:
                result = await maybe_deferred_to_future(deferToThread(self._fetch, item))
            except OSError as error:  # includes every requests error
                result, item["not_downloaded"] = None, str(error) or type(error).__name__
            else:
                if result is None:
                    item["not_downloaded"] = BLOCKED
            if result:
                item["files"] = [result]
            else:
                logger.warning("Not downloaded (%s): %s", item["not_downloaded"], item["url"])
        return item

    def _allowed(self, url):
        if not self.obey_robots:
            return True
        parts = urlparse(url)
        response = requests.get(
            f"{parts.scheme}://{parts.netloc}/robots.txt", timeout=60, headers={"User-Agent": self.user_agent}
        )
        if 400 <= response.status_code < 500:  # the site has no robots.txt
            return True
        response.raise_for_status()
        # Protego is the parser Scrapy uses; Python's own ignores * wildcards.
        return Protego.parse(response.text).can_fetch(url, self.user_agent)

    def _open(self, url, headers):
        """Start a download, checking robots.txt again at every redirect.

        The portals redirect to storage hosts with rules of their own.
        Returns None if robots.txt forbids the file.
        """
        for _ in range(10):
            if not self._allowed(url):
                return None
            response = requests.get(
                url,
                stream=True,
                timeout=(30, 600),
                allow_redirects=False,
                headers={"User-Agent": self.user_agent, **headers},
            )
            if not response.is_redirect:
                response.raise_for_status()
                return response
            response.close()
            url = urljoin(url, response.headers["Location"])
        raise requests.TooManyRedirects(url)

    def _fetch(self, item):
        """Download one file; None if robots.txt forbids it."""
        url = item["stream_url"]
        relative = target_path(item, url)
        path = self.store / relative
        unchanged = {"url": url, "path": relative, "status": "uptodate"}

        headers = self.state.request_headers(item, url, relative)
        if headers is None:
            return unchanged
        response = self._open(url, headers)
        if response is None:
            return None

        path.parent.mkdir(parents=True, exist_ok=True)
        partial = path.with_name(path.name + ".part")
        with response:
            if response.status_code == 304:
                self.state.confirm(relative)
                return unchanged
            with open(partial, "wb") as handle:
                for chunk in response.iter_content(chunk_size=1024 * 1024):
                    handle.write(chunk)
        return self.state.store_download(partial, relative, item, url, response.headers)


class PageFilesPipeline:
    """Pages a spider has already read (see TrackerSpider.page_item), saved like any other file."""

    def __init__(self, settings):
        self.state = FileState(settings["FILES_STORE"], settings)

    @classmethod
    def from_crawler(cls, crawler):
        return cls(crawler.settings)

    def process_item(self, item, spider=None):
        if "content" not in item:
            return item
        content = item.pop("content")  # not for the pull log
        relative = target_path(item, item["url"])
        path = self.state.store / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        partial = path.with_name(path.name + ".part")
        partial.write_bytes(content)
        try:
            item["files"] = [self.state.store_download(partial, relative, item, item["url"], {})]
        except OSError as error:
            item["files"], item["not_downloaded"] = [], str(error)
            logger.warning("Not saved (%s): %s", error, relative)
        return item


class PullReportPipeline:
    """Runs last: sums up the pull, and lists the files robots.txt blocked.

    The sums go to data/raw/_logs/<spider>.json, from which pipeline.py tells
    whoever started the pull what is missing.

    The list goes to data/raw/_blocked/<spider>.json, which is the input of
    tracker_scrapers.browser_fetch; it fetches those whose dataset is marked
    "browser: true" in sources.yaml. A blocked file stays listed once the
    browser has fetched it, with the date the publisher last changed it.
    """

    def __init__(self, crawler):
        self.crawler = crawler
        self.counts = Counter()
        self.subdirs = set()
        self.blocked = []
        self.list_path = Path(crawler.settings["FILES_STORE"], "_blocked", f"{crawler.spider.name}.json")
        self.before = []
        if self.list_path.exists():
            self.before = json.loads(self.list_path.read_text(encoding="utf-8"))
        self.listed = {entry["url"] for entry in self.before}

    @classmethod
    def from_crawler(cls, crawler):
        return cls(crawler)

    def process_item(self, item, spider=None):
        if item.get("dry_run"):
            return item
        self.subdirs.add(item.get("subdir"))
        fetched = False
        for result in item.get("files", []):
            fetched = fetched or result["status"] != "uptodate"
            self.counts["unchanged" if result["status"] == "uptodate" else "downloaded"] += 1
        reason = item.get("not_downloaded")
        if reason == BLOCKED or (item.get("url") in self.listed and not fetched):
            entry = {
                "spider": item["source"],
                "subdir": item["subdir"],
                "name": item.get("resource_name"),
                "url": item["url"],
                "last_modified": item.get("last_modified"),
            }
            if item.get("filename"):
                entry["filename"] = item["filename"]
            self.blocked.append(entry)
        if reason:
            self.counts["blocked" if reason == BLOCKED else "failed"] += 1
        return item

    def save_summary(self, name, pages_failed):
        path = Path(self.crawler.settings["FILES_STORE"], "_logs", f"{name}.json")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({**self.counts, "pages_failed": pages_failed}), encoding="utf-8")

    def close_spider(self, spider=None):
        name = self.crawler.spider.name
        pages_failed = self.crawler.stats.get_value("pages_failed", 0)
        if pages_failed:
            logger.warning("%s: %d pages could not be read; run it again", name, pages_failed)
        logger.info(
            "%s: %d downloaded, %d unchanged, %d failed, %d blocked by robots.txt",
            name,
            *(self.counts[key] for key in ("downloaded", "unchanged", "failed", "blocked")),
        )
        self.save_summary(name, pages_failed)

        # A run with only= has not looked at the other folders; keep their entries.
        entries = [e for e in self.before if e["subdir"] not in self.subdirs] + self.blocked
        if entries != self.before:
            self.list_path.parent.mkdir(parents=True, exist_ok=True)
            self.list_path.write_text(json.dumps(entries, indent=1, ensure_ascii=False), encoding="utf-8")
