"""Which documents there are: files under data/raw, with what the spiders noted about each."""

import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from analysis import text
from tracker_scrapers.pipelines import file_sha256, target_path

YEAR_IN_NAME = re.compile(r"(?<!\d)((?:19|20)\d\d)(?!\d)")
SHORT_YEAR = re.compile(r"en(\d\d)(?!\d)")  # the Ontario auditor's names: 308en97.pdf
DATE_FORMATS = ("%Y-%m-%d", "%B %d, %Y", "%Y-%m", "%B %Y")


@dataclass
class Document:
    family: object
    path: Path
    sha256: str
    title: str
    date: str | None  # as YYYY-MM-DD, or only the year if that is all the file name gives
    period_end: str | None
    url: str | None
    pages: int
    tokens: int
    page_counts: dict  # {status: pages}
    repeated: dict = field(default_factory=dict)  # {page: the file that is read for it}
    amounts: int = 0  # about how many numbers its records should hold
    amount_lines: int = 0  # lines that they are on
    error: str | None = None

    @property
    def ocr_pages(self):
        return sum(self.page_counts.get(status, 0) for status in text.NEEDS_OCR)


def standard_date(value):
    for form in DATE_FORMATS:
        try:
            return datetime.strptime((value or "").strip(), form).date().isoformat()
        except ValueError:
            continue
    return None


def date_from_name(name):
    if years := YEAR_IN_NAME.findall(name):
        return max(years)
    if short := SHORT_YEAR.search(name):
        return f"{19 if int(short[1]) > 70 else 20}{short[1]}"
    return None


def pull_records(raw, spiders):
    """What the pull logs say of each file, {path under data/raw: record}. The newest log wins."""
    records = {}
    logs = [log for spider in spiders for log in (raw / "_pulls").glob(f"{spider}-*.jsonl")]
    for log in sorted(logs, key=lambda path: path.name.split("-", 1)[1]):
        with open(log, encoding="utf-8") as lines:
            for line in lines:
                item = json.loads(line)
                if item.get("url"):
                    records[target_path(item, item["url"])] = item
    return records


def title_of(record, path):
    """The title as listed, with the link's own words when they add something."""
    title, link = record.get("title"), record.get("link_text")
    if title and link and link not in title and not re.search(r"\bpdf\b|full report|^read ", link, re.I):
        return f"{title}: {link}"
    return title or link or path.stem


class Index:
    """What is known of each file's pages, so that unchanged files are not opened again.

    Each page is [fingerprint, status, tokens, amounts, lines with amounts].
    """

    def __init__(self, folder):
        self.path = folder / "_index.json"
        self.entries = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}

    def entry(self, path, relative, family, folder):
        stat = path.stat()
        key = f"{stat.st_size}|{stat.st_mtime_ns}|{text.reader_of(path)}|{family.content}"
        entry = self.entries.get(relative)
        if entry and entry["key"] == key:
            return entry, False
        sha256 = file_sha256(path)
        pages = text.pages_of(path, sha256, folder, family.content)
        entry = {
            "key": key,
            "sha256": sha256,
            "pages": [
                [text.fingerprint(page), page.status, page.tokens, *text.count_amounts(page.text)]
                for page in pages
            ],
            "error": None if pages else "the file could not be opened",
        }
        self.entries[relative] = entry
        return entry, True

    def save(self):
        text.write_json(self.path, self.entries, indent=None)


def files_of(family, raw):
    folder = raw / family.folder
    return [
        path
        for path in sorted(folder.glob(family.files))
        if path.is_file() and not (family.skip and re.search(family.skip, path.name))
    ]


def chosen(settings, only):
    """{family: its files} for the names given: families, or parts of a file name or path."""
    result = {}
    for family in settings.families.values():
        files = files_of(family, settings.raw)
        if only and family.name not in only:
            files = [
                path
                for path in files
                if any(name in path.relative_to(settings.raw).as_posix() for name in only if "." in name)
            ]
        elif not only and not family.default:
            files = []
        if files:
            result[family.name] = files
    return result


def repeats(entries):
    """{file: {page: the file that also has it}} for pages that several files of a family hold.

    An annual report is often published whole and by chapter. Each page is read once, in the
    shortest file that has it, so that a chapter stays complete and the whole report gives the rest.
    """
    owner, repeated = {}, {}
    for relative, entry in sorted(entries.items(), key=lambda pair: (len(pair[1]["pages"]), pair[0])):
        for number, (mark, *_) in enumerate(entry["pages"], 1):
            if mark and owner.setdefault(mark, relative) != relative:
                repeated.setdefault(relative, {})[number] = owner[mark]
    return repeated


def describe(family, path, record, entry, repeated):
    own = [page for number, page in enumerate(entry["pages"], 1) if number not in repeated]
    counts = {}
    for _, status, *_ in own:
        counts[status] = counts.get(status, 0) + 1
    if repeated:
        counts[text.REPEATED] = len(repeated)
    read = [page for page in own if page[1] == text.TEXT]
    return Document(
        family=family,
        path=path,
        sha256=entry["sha256"],
        title=title_of(record, path),
        date=date_of(path, record),
        period_end=record.get("period_end"),
        url=record.get("url"),
        pages=len(entry["pages"]),
        tokens=sum(page[2] for page in read),
        amounts=sum(page[3] for page in read),
        amount_lines=sum(page[4] for page in read),
        page_counts=counts,
        repeated=repeated,
        error=entry["error"],
    )


def date_of(path, record):
    return standard_date(record.get("date")) or record.get("period_end") or date_from_name(path.name)


def documents(settings, only=(), limit=None, report=print):
    """The documents to read, by family and newest first. Reads the text of those that are new.

    ``limit`` is per family, and is applied after sorting. A file whose every page is in others is
    left out.
    """
    index = Index(settings.texts)
    wanted = chosen(settings, only)
    spiders = {settings.families[name].folder.split("/")[0] for name in wanted}
    records = pull_records(settings.raw, sorted(spiders))
    result, new = [], 0
    for name, chosen_paths in wanted.items():
        family, entries, paths = settings.families[name], {}, {}
        for path in files_of(family, settings.raw):  # all of them, to know which pages repeat
            relative = path.relative_to(settings.raw).as_posix()
            entries[relative], is_new = index.entry(path, relative, family, settings.texts)
            paths[relative] = path
            new += is_new
            if is_new and new % 100 == 0:
                report(f"  read the text of {new} new files, now in {name}")
                index.save()
        repeated = repeats(entries)
        found = [
            describe(family, path, records.get(relative, {}), entries[relative], repeated.get(relative, {}))
            for relative, path in paths.items()
            if path in set(chosen_paths)
        ]
        found = [document for document in found if document.tokens or document.ocr_pages or document.error]
        found.sort(key=lambda document: (document.date or "", document.path.name), reverse=True)
        result += found[:limit]
    if new:
        index.save()
    return result


def unlisted(settings):
    """Saved PDFs that no family covers."""
    covered = {path for family in settings.families.values() for path in files_of(family, settings.raw)}
    return sorted(path for path in settings.raw.rglob("*.pdf") if path not in covered)
