"""The files for programs: the catalogue, summaries, llms.txt, sitemap and robots.txt."""

import json
import re
from pathlib import Path

import pytest

from export.access import FULL_LIMIT, one_file
from export.common import time_series
from export.config import NAMED_ITEMS
from export.site import FILES, PAGES, RULES, setting
from export.sources import LICENCES, SOURCES, STATCAN_LICENCE, attribution, licence_rows
from export.summaries import find, lines, summary
from ingest.common import connect, replace_source

ROOT = Path(__file__).parents[1]
STATIC = ROOT / "web" / "static"
# Fields of a page that its summary prints in their own way, or that only the charts need.
HANDLED = {
    "meta", "answer", "answer_counted", "stats", "notes", "differences", "level",
    "programs_budget_label", "panel_headlines", "marked_years", "public_salaries", "annual_accounts", "record_lists",
}  # fmt: skip


def published(name):
    return json.loads((STATIC / "data" / f"{name}.json").read_text(encoding="utf-8"))


def text_of(name):
    return (STATIC / "summaries" / f"{name}.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("name", PAGES)
def test_every_part_of_a_page_is_in_its_summary_or_named_there(name, schema_of):
    schema = schema_of(name)
    fields = set(schema["definitions"][schema["$ref"].rsplit("/", 1)[1]]["properties"])
    listed = {section.field for section in PAGES[name].sections} | {field for field, _ in PAGES[name].lists}
    covered = {field.split(".")[0] for field in listed}
    # "sources" of a page is the ridings page's own footer, printed under its licences.
    assert fields - covered - HANDLED - ({"sources"} if name == "ridings" else set()) == set()
    assert covered - fields == set()


def test_titles_are_the_ones_on_the_site():
    source = "\n".join(
        path.read_text(encoding="utf-8")
        for path in sorted((ROOT / "web" / "src").rglob("*"))
        if path.suffix in {".svelte", ".ts"}
    )
    # "Contracts awarded without competition: by value" is one panel of a chart with that title.
    titles = {page.title for page in PAGES.values()} | {
        section.title.split(": ")[0] for page in PAGES.values() for section in page.sections
    }
    own = {
        "Expenses, by group of members",
        "What can be explored",
        "The rules, and how many match each",
        "Votes that decided a money measure",
    }
    assert {title for title in titles - own if title not in source} == set()


@pytest.mark.parametrize("name", PAGES)
def test_committed_summary_is_made_from_the_committed_data(name):
    data = published(name)
    text = text_of(name)
    assert text == summary(name, PAGES[name], data), "run the export again"
    assert all(rule in text for rule in RULES)
    for item in data.get("stats", []):
        if item["value"] is not None:
            shown = {
                "cad": f"${abs(item['value']):,.0f}",
                "cad_each": f"${abs(item['value']):,.2f}",
                "percent": f"{item['value']:.1%}",
                "count": f"{item['value']:,}",
            }
            assert f"| {item['label']} | {shown[item['unit']]} | {item['period_label']} |" in text.replace(
                "| -$", "| $"
            )


def test_figures_of_a_series_and_a_total_match_the_data():
    data, text = published("overview"), text_of("overview")
    federal = data["spending_by_level"]["nominal"][0]["points"][-1]
    assert f"| {federal[0][:4]}-{int(federal[0][2:4]) + 1} | ${federal[1]:,} |" in text
    health = next(row for row in data["all_governments"]["rows"] if row["label"] == "Health")
    assert f"| Health | ${health['value']:,} |" in text


def named_under(text, label):
    """The first table under a signal of the closer-look summary, as rows of cells."""
    block = text.split(f"\n### {label}\n")[1].split("\n### ")[0].split("\n## ")[0]
    lines = (
        block.split("\n| ---")[0].splitlines()[-1:]
        + block.split("\n| ---")[1].split("\n\n")[0].splitlines()[1:]
    )
    return block, [
        [cell.replace("\\|", "|") for cell in re.split(r"(?<!\\) \| ", line[2:-2])] for line in lines
    ]


def test_closer_look_summary_names_the_first_items_of_the_page_with_their_rule():
    """The order is that of CloserLook.svelte, worked out here from the page's data on its own."""
    data, text = published("flags"), text_of("flags")
    assert "not proof of waste" in text
    for signal in data["signals"]:
        rows = [
            (
                len(block["years"]),
                sum(year["amount"] or 0 for year in block["years"]),
                block["metric"],
                row,
                block,
            )
            for row in data["initiatives"]
            for block in row["signals"]
            if block["signal"] == signal["id"]
        ]
        rows.sort(key=lambda found: found[:3] if signal["order"] == "years" else found[1:3], reverse=True)
        block, (header, *cells) = named_under(text, signal["label"])
        for said in (signal["rule"], f"Ordinary reason: {signal['ordinary_reason']}", "not proof of waste"):
            assert said in block and block.index(said) < block.index("| ---")
        assert len(cells) == min(NAMED_ITEMS, len(rows))
        for (years, amount, metric, row, _), found in zip(rows, cells, strict=False):
            shown = dict(zip(header, found, strict=True))
            assert shown["Organization"] == " ".join(row["organization"].split())
            assert shown.get("Program", "—") == " ".join((row["program"] or "—").split())
            assert shown["Years raised"] == str(years)
            unit = f"{metric:.1%}" if signal["metric_unit"] == "percent" else f"{metric:,}"
            assert shown[signal["metric_label"]].removeprefix("up to ") == unit
            if signal["amount_label"]:
                assert shown[signal["amount_label"]] == f"${amount:,}"


def test_named_items_are_fewer_before_the_one_file_is_left_out(monkeypatch):
    data = {"flags": published("flags")}
    longest = one_file("", data)
    assert longest
    monkeypatch.setattr("export.access.FULL_LIMIT", len(longest.encode()) - 1)
    shorter = one_file("", data)
    assert shorter and len(shorter) < len(longest)
    assert shorter.count("Ordinary reason:") == longest.count("Ordinary reason:")
    monkeypatch.setattr("export.access.FULL_LIMIT", 10)
    assert one_file("", data) is None


def test_every_licence_a_source_names_has_its_terms():
    named = {info["licence"] for info in SOURCES.values()} - {None}
    assert named - set(LICENCES) == set(), "add it to LICENCES in export/sources.py"
    assert all(terms.url.startswith("https://") and terms.conditions for terms in LICENCES.values())


def test_attribution_is_filled_in_for_each_source():
    words = attribution(STATCAN_LICENCE, "Statistics Canada, table 1", "2026-03-31")
    assert words and words.startswith("Adapted from Statistics Canada, table 1, 2026-03-31. ")
    assert attribution(None, "A source", None) is None
    (row,) = licence_rows({STATCAN_LICENCE})
    assert "[name of the source]" in row["attribution"]


def test_politicians_summary_names_no_member():
    text = text_of("politicians")
    assert not [row["name"] for row in published("politicians")["people"]["rows"] if row["name"] in text]


def test_governments_with_different_years_never_share_a_row():
    from datetime import date

    block = time_series(
        [
            ("ontario", "Ontario", "ontario", {date(2024, 4, 1): 10, date(2025, 4, 1): 20}),
            ("toronto", "Toronto", "toronto", {date(2024, 1, 1): 1, date(2025, 1, 1): 2}),
        ],
        "year",
        "cad",
        [],
        events=[
            {
                "date": "2025-01-01",
                "label": "Count widened",
                "text": "More is counted.",
                "kind": "break",
                "series_key": "toronto",
            }
        ],
    )
    assert block
    first, second, change = lines(block, block["nominal"], "cad")
    assert first.splitlines()[0] == "| Period | Ontario |"
    assert second.splitlines()[-1] == "| 2025 | $2 |"
    assert change == "Break at 2025, Toronto (count widened): More is counted."


def test_catalogue_describes_every_file(tmp_path, run_export):
    con = connect(tmp_path / "test.duckdb")
    replace_source(
        con,
        "core.contracts",
        "toronto.awarded_contracts",
        """SELECT 'toronto' AS level, 'C-' || range AS contract_id, 'Transit' AS organization, 'Acme' AS vendor,
                  DATE '2023-01-01' + (range * 30)::INTEGER AS contract_date, 1000 AS value,
                  'competitive' AS procurement_method
           FROM range(36)""",
    )
    con.close()
    _, files = run_export()
    out = tmp_path / "out"
    listed = json.loads((out / "data" / "index.json").read_text(encoding="utf-8"))["files"]
    assert sum(row["files"] for row in listed) == len(files)
    contracts = next(row for row in listed if row["path"] == "/data/contracts.json")
    assert contracts["bytes"] == (out / "data" / "contracts.json").stat().st_size
    source = next(row for row in contracts["sources"] if row["key"] == "toronto.awarded_contracts")
    assert source["counted_as"] == ["contract ceilings at award"]
    assert source["licence"] == SOURCES["toronto.awarded_contracts"]["licence"]
    for row in listed:
        assert (STATIC / row["schema"].lstrip("/")).exists(), row["path"]
        assert row["summary"] is None or (out / row["summary"].lstrip("/")).exists()

    site = setting("SITE_URL")
    assert f"Sitemap: {site}/sitemap.xml" in (out / "robots.txt").read_text(encoding="utf-8")
    addresses = re.findall(r"<loc>(.+?)</loc>", (out / "sitemap.xml").read_text(encoding="utf-8"))
    assert {f"{site}{page.path}" for page in PAGES.values()} <= set(addresses)
    index = (out / "llms.txt").read_text(encoding="utf-8")
    assert index.startswith(f"# {setting('SITE_NAME')}\n\n> ")
    for link in re.findall(r"\]\(([^)]+)\)", index):
        if link.startswith(site) and "{" not in link:
            assert (out / link.removeprefix(f"{site}/")).exists(), link


def test_files_are_registered_for_every_folder_of_the_site():
    from export.pages import LISTS
    from export.pages import PAGES as EXPORTED

    assert set(PAGES) | {family.path for family in FILES if "/" not in family.path} == set(EXPORTED)
    assert {family.path.split("/")[0] for family in FILES if "/" in family.path} == set(LISTS)


def test_all_summaries_fit_in_one_file():
    """When this fails, llms-full.txt is no longer written: raise the limit or shorten the summaries."""
    assert (STATIC / "llms-full.txt").stat().st_size <= FULL_LIMIT


def test_a_missing_block_is_left_out():
    assert find({"annual_accounts": None}, "annual_accounts.timeline") is None
