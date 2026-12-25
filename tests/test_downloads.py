"""Which files are fetched again (FileState), and the browser step. Nothing is downloaded."""

import asyncio
import json
import os

import pytest
from playwright.sync_api import Error
from scrapy import Request
from scrapy.http import Response
from scrapy.pipelines.media import FileException
from scrapy.settings import Settings
from scrapy.utils.test import get_crawler

import pipeline
from tracker_scrapers import browser_fetch
from tracker_scrapers.base import browser_datasets, load_sources
from tracker_scrapers.pipelines import (
    FIREWALL_LIMIT,
    NOT_A_PDF,
    NOT_THE_FILE,
    STOPPED,
    FileState,
    RawFilesPipeline,
)
from tracker_scrapers.spiders.page_links import PageLinksSpider

URL = "https://example.org/download/budget.csv"
PATH = "portal/budget/budget.csv"
DAY = 86400


@pytest.fixture
def state(tmp_path):
    return FileState(tmp_path, Settings({"FILES_EXPIRES": 20}))


def item(**extras):
    return {"source": "portal", "subdir": "budget", "url": URL, **extras}


def save(state, content=b"a,b\n", relative=PATH, headers=None, **extras):
    """Store a finished download, as the pipelines and the browser step do."""
    partial = state.store / f"{relative}.part"
    partial.parent.mkdir(parents=True, exist_ok=True)
    partial.write_bytes(content)
    return state.store_download(partial, relative, item(**extras), URL, headers or {})


def is_current(state, **extras):
    return state.request_headers(item(**extras), URL, PATH) is None


# --- FileState --------------------------------------------------------------------


def test_file_with_a_publisher_date_is_fetched_again_only_when_that_changes(state):
    assert not is_current(state, last_modified="2026-01-01")
    save(state, last_modified="2026-01-01")
    assert is_current(state, last_modified="2026-01-01")
    assert not is_current(state, last_modified="2026-02-01")


def test_changed_file_with_min_days_waits(state):
    save(state, last_modified="2026-01-01")
    assert is_current(state, last_modified="2026-01-02", min_days=7)
    assert not is_current(state, last_modified="2026-01-02")
    record_path = state.store / "_state" / f"{PATH}.json"
    record = json.loads(record_path.read_text())
    record_path.write_text(json.dumps({**record, "checked_at": "2026-01-01T00:00:00+00:00"}))
    assert not is_current(state, last_modified="2026-01-02", min_days=7)
    # A file that is missing or was cut short is fetched whatever its age.
    save(state, last_modified="2026-01-01")
    (state.store / PATH).write_bytes(b"a")
    assert not is_current(state, last_modified="2026-01-02", min_days=7)


def test_file_cut_short_or_from_another_address_is_fetched_again(state):
    save(state, immutable=True)
    assert is_current(state, immutable=True)
    assert state.request_headers(item(immutable=True), URL + "?v=2", PATH) == {}
    (state.store / PATH).write_bytes(b"a")
    assert not is_current(state, immutable=True)


def test_file_that_becomes_final_is_fetched_one_last_time(state):
    save(state)  # e.g. the newest quarter, when it could still change
    assert is_current(state)
    assert not is_current(state, immutable=True)
    save(state, immutable=True)
    assert is_current(state, immutable=True)


def test_final_file_without_a_record_is_kept(state):
    save(state)
    (state.store / "_state" / f"{PATH}.json").unlink()
    assert is_current(state, immutable=True)


def test_file_without_a_date_goes_by_age(state):
    save(state)
    assert is_current(state)
    assert not is_current(state, expires_days=0)
    record_path = state.store / "_state" / f"{PATH}.json"
    record = json.loads(record_path.read_text())
    record_path.write_text(json.dumps({**record, "checked_at": "2020-01-01T00:00:00+00:00"}))
    assert not is_current(state)


def test_identical_download_leaves_the_file_untouched(state):
    assert save(state, last_modified="2026-01-01")["status"] == "downloaded"
    path = state.store / PATH
    os.utime(path, (DAY, DAY))
    assert save(state, last_modified="2026-02-01")["status"] == "uptodate"
    assert path.stat().st_mtime == DAY
    assert is_current(state, last_modified="2026-02-01")
    assert save(state, b"new\n")["status"] == "downloaded"
    assert path.read_bytes() == b"new\n"
    assert not path.with_name("budget.csv.part").exists()


@pytest.mark.parametrize(
    ("relative", "content", "reason"),
    [
        ("portal/budget/a.pdf", b"<html>Blocked", NOT_A_PDF),
        (PATH, b"", "the file is empty"),
        (PATH, b"\xef\xbb\xbf\n<!DOCTYPE html><title>Blocked", NOT_THE_FILE),
        ("portal/budget/a.zip", b"<html>Blocked", NOT_THE_FILE),
        ("portal/budget/a.xlsx", b'{"error": "try later"}', NOT_THE_FILE),
        ("portal/budget/a.xml", b"<HTML>Blocked", NOT_THE_FILE),
    ],
)
def test_unusable_download_is_rejected_and_the_old_file_kept(state, relative, content, reason):
    path = state.store / relative
    path.parent.mkdir(parents=True)
    path.write_bytes(b"old")
    with pytest.raises(OSError, match=reason):
        save(state, content, relative)
    assert path.read_bytes() == b"old"
    assert not (state.store / f"{relative}.part").exists()


# --- A site that stops us -----------------------------------------------------------


def test_nothing_more_is_requested_from_a_host_whose_firewall_answers(tmp_path):
    spider = PageLinksSpider()
    crawler = get_crawler(PageLinksSpider, {"FILES_STORE": str(tmp_path)})
    crawler.spider = spider
    pipeline = RawFilesPipeline.from_crawler(crawler)
    pipeline.open_spider()

    def answer(body, url="https://example.org/a.pdf"):
        request = Request(url)
        pdf = {**item(url=url), "filename": "a.pdf"}
        assert pipeline.media_to_download(request, pipeline.spiderinfo, item=pdf) is None
        response = Response(url, body=body, request=request)
        return asyncio.run(pipeline.media_downloaded(response, request, pipeline.spiderinfo, item=pdf))

    for _ in range(FIREWALL_LIMIT - 1):
        with pytest.raises(FileException, match=NOT_A_PDF):
            answer(b"<html>Blocked")
    answer(b"%PDF-1")  # a good file in between starts the count again
    for _ in range(FIREWALL_LIMIT):
        with pytest.raises(FileException, match=NOT_A_PDF):
            answer(b"<html>Blocked")
    with pytest.raises(FileException, match=STOPPED):
        answer(b"%PDF-2")
    answer(b"%PDF-2", "https://elsewhere.example.org/a.pdf")


# --- Browser step -----------------------------------------------------------------


def test_only_datasets_marked_browser_are_opted_in():
    sources = {
        "portal": {
            "base": "https://example.org",
            "datasets": [
                {"name": "budget", "browser": True},
                {"name": "grants"},
                {"name": "awards", "browser": False},
            ],
        },
        "parliament": {"sessions": ["45-1"]},
    }
    approved = browser_datasets(sources)
    assert approved == {("portal", "budget")}
    assert browser_fetch.is_opted_in(item(), approved)
    assert browser_fetch.is_opted_in(item(subdir="budget/2024"), approved)
    assert not browser_fetch.is_opted_in(item(subdir="grants"), approved)
    assert not browser_fetch.is_opted_in(item(source="other"), approved)


def test_canadabuys_is_opted_in():
    # That site bars nearly every bot. The owner approved using a browser there on 2026-12-24.
    assert {name for _, name in browser_datasets(load_sources()) if name.startswith("canadabuys")} == {
        "canadabuys_award_notices",
        "canadabuys_contract_history",
    }


def write_list(store, name, *entries):
    path = store / "_blocked" / f"{name}.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps([{"spider": name, **entry} for entry in entries]))


def test_listed_files_come_from_all_lists_or_the_named_ones(state):
    write_list(state.store, "a", {"subdir": "x", "url": URL})
    write_list(state.store, "b", {"subdir": "y", "url": URL})
    assert [i["source"] for i in browser_fetch.listed_files(state.store)] == ["a", "b"]
    assert [i["source"] for i in browser_fetch.listed_files(state.store, ["b"])] == ["b"]


def test_browser_fetches_only_new_and_changed_files_under_the_listed_names(state):
    fetched = []

    def download(url, path):
        fetched.append(url)
        path.write_bytes(url.encode())

    # Two files with one name at the source; the spider gave each its own.
    first, second = "https://example.org/1/data.csv", "https://example.org/2/data.csv"
    entries = [
        {"subdir": "budget", "url": first, "filename": "data-1.csv", "last_modified": "2026-01-01"},
        {"subdir": "budget", "url": second, "filename": "data-2.csv", "last_modified": "2026-01-01"},
    ]

    def run():
        fetched.clear()
        write_list(state.store, "portal", *entries)
        return browser_fetch.fetch_all(browser_fetch.listed_files(state.store), state, download, pause=0)

    assert run() == {"downloaded": 2}
    folder = state.store / "portal" / "budget"
    assert (folder / "data-1.csv").read_text() == first
    assert (folder / "data-2.csv").read_text() == second

    assert run() == {"unchanged": 2}
    assert fetched == []

    # The publisher gives a new date, but the content turns out to be the same.
    os.utime(folder / "data-2.csv", (DAY, DAY))
    entries[1]["last_modified"] = "2026-02-01"
    assert run() == {"unchanged": 2}
    assert fetched == [second]
    assert (folder / "data-2.csv").stat().st_mtime == DAY


def test_browser_failure_is_reported_and_the_rest_still_fetched(state, capsys):
    def download(url, path):
        if "bad" in url:
            raise Error("net::ERR_CONNECTION_RESET\ncall log")
        path.write_bytes(b"ok")

    urls = ["https://example.org/bad.csv", "https://example.org/good.csv"]
    items = [item(url=url) for url in urls]
    assert browser_fetch.fetch_all(items, state, download, pause=0) == {"failed": 1, "downloaded": 1}
    assert "FAILED   portal/budget/bad.csv: net::ERR_CONNECTION_RESET\n" in capsys.readouterr().out


def test_pipeline_browser_step_runs_the_filtering_script(monkeypatch):
    commands = []
    monkeypatch.setattr(pipeline, "run", lambda command, **_: commands.append(command[1:]) or 0)
    pipeline.browser([], False)
    assert commands == [["-m", "tracker_scrapers.browser_fetch"]]
