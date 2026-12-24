"""Ontario's Estimates and quarterly finances, on made-up pages laid out like the published ones."""

import pytest
from lxml import html

from ingest import ontario_pages

FOLDERS = {
    "estimates": ("reports", "ontario_estimates"),
    "quarterly": ("reports", "ontario_quarterly_finances"),
}


def table(rows, caption=None):
    cells = "".join("<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in rows)
    return f"<table>{f'<caption>{caption}</caption>' if caption else ''}{cells}</table>"


@pytest.fixture
def add_page(raw_dir):
    def add(kind, name, title, *parts):
        path = raw_dir.joinpath(*FOLDERS[kind], name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"<main><h1>{title}</h1>{''.join(parts)}</main>", encoding="utf-8")

    return add


HEADER = ["Vote", "Program", "Estimates2023–24 $", "Estimates2022–23 $", "Difference", "Actual2021–22 $"]
VOLUME = "expenditure-estimates-volume-1-table-contents-2023-24--"


def add_summary(add_page, total="$1,310"):
    add_page(
        "estimates",
        f"{VOLUME}summary-table-10-operating-and-capital-2023-24.html",
        "Summary table 10",
        table(
            [
                ["Ministry", "Operating and capital expense 2023-24 Estimates", "2022-23", "2021-22"],
                ["Farms", "$1,010", "-", "-"],
                ["Lost Page", "$300", "-", "-"],
                ["Total", total, "-", "-"],
            ]
        ),
    )


def add_farms(add_page):
    add_page(
        "estimates",
        f"{VOLUME}expenditure-estimates-ministry-farms-2023-24.html",
        "Expenditure Estimates for the Ministry of Farms (2023–24)",
        table(
            [
                HEADER,
                ["", "Operating expense", "", "", "", ""],
                ["101", "Farm Program", "$900", "$1", "-", "$5"],
                ["", "Less: Special Warrants", "400", "-", "-", "-"],
                ["", "Total operating expense to be voted", "$500", "-", "-", "-"],
                ["", "Special Warrants", "400", "-", "-", "-"],
                ["", "Statutory appropriations", "$110", "-", "-", "-"],
                ["", "Ministry total operating expense", "$1,010", "-", "-", "-"],
                ["", "Consolidation adjustment - Schools", "($70)", "-", "-", "-"],
                ["", "Total including consolidation &amp; other adjustments", "$940", "-", "-", "-"],
                ["", "Operating assets", "", "", "", ""],
                ["101", "Farm Program", "$5,000", "-", "-", "-"],
                ["", "Ministry total operating assets", "$5,000", "-", "-", "-"],
            ]
        ),
        # Published with the wrong caption: its total says what it is.
        table(
            [
                HEADER,
                ["", "Consolidation adjustment - Schools", "$8", "-", "-", "-"],
                ["", "Total including consolidation &amp; other adjustments", "$8", "-", "-", "-"],
            ],
            "Capital expense",
        ),
    )


def test_estimates_take_each_years_own_lines(con, rows, add_page):
    add_summary(add_page)
    add_farms(add_page)
    ontario_pages.load_estimates(con)
    found = rows(con, "SELECT * FROM core.spending ORDER BY amount DESC")
    # Money released early is inside the program. Adjustments and assets are not expenses.
    # The ministry without a page comes from the summary table, whole.
    assert [(row["organization"], row["program"], row["category"], row["amount"]) for row in found] == [
        ("Ministry of Farms", "Farm Program", "Operating", 900),
        ("Lost Page", None, None, 300),
        ("Ministry of Farms", "Statutory appropriations", "Operating", 110),
    ]
    assert {(row["source"], row["fiscal_year"], row["measure"], row["grain"]) for row in found} == {
        ("ontario.estimates", "2023-24", "budget", "year")
    }


def test_estimates_must_add_up_to_the_summary_table(con, add_page):
    add_summary(add_page, total="$2,000")
    add_farms(add_page)
    with pytest.raises(ValueError, match="2023-24: ministries add up to 1,310, not 2,000"):
        ontario_pages.load_estimates(con)


def test_a_section_with_a_wrong_caption_is_known_by_its_total():
    lines = [
        HEADER,
        ["101", "Farm Program", "$1", "-", "-", "-"],
        ["", "Total Capital Expense to be Voted", "$1", "-", "-", "-"],
    ]
    tree = html.fromstring(f"<main>{table(lines, 'Operating Expense')}</main>")
    assert [row["category"] for row in ontario_pages.estimates_rows(tree)] == ["Capital"]


def finances(rows, total):
    names = [[f"Small {letter} (Total)", "1.0", "1.0", "–"] for letter in "abcdefghijklmnopqr"]
    return table(
        [
            ["Ministry Expense", "2023–242023 Budget", "2023–24Current Outlook", "2023–24In-Year Change"],
            *names,
            *rows,
            ["Interest on Debt", "10.0", "9.0", "(1.0)"],
            ["Total Expensefootnote 2[2]", *total, ""],
        ],
        "Table 5Total Expense($ Millions)",
    )


def test_quarterly_finances_keep_the_newest_edition(con, rows, add_page):
    parts = [
        ["Farms (Base)", "80.0", "80.0", "–"],
        ["Farms — Time-Limited Investments", "20.0", "30.0", "10.0"],
        ["Farms (Total)7", "100.0", "110.0", "10.0"],
        ["COVID-19 Health Response17", "5.0", "5.0", "–"],
    ]
    first = [
        *parts[:1],
        ["Farms — Time-Limited Investments", "20.0", "20.0", "–"],
        ["Farms (Total)7", "100.0", "100.0", ""],
    ]
    add_page(
        "quarterly",
        "2023-24-first-quarter-finances.html",
        "Q1",
        finances([*first, parts[3]], ["133.0", "132.0"]),
    )
    add_page("quarterly", "2023-24-third-quarter-finances.html", "Q3", finances(parts, ["133.0", "142.0"]))
    ontario_pages.load_quarterly_finances(con)
    query = "SELECT measure, amount FROM core.spending WHERE organization = '{}' ORDER BY measure"
    assert [tuple(r.values()) for r in rows(con, query.format("Farms"))] == [
        ("budget", 100_000_000),
        ("planned", 110_000_000),
    ]
    assert [r["amount"] for r in rows(con, query.format("COVID-19 Health Response"))] == [5_000_000] * 2
    totals = rows(con, "SELECT measure, sum(amount) AS total FROM core.spending GROUP BY 1 ORDER BY 1")
    assert [r["total"] for r in totals] == [133_000_000, 142_000_000]
    assert con.execute("SELECT count(DISTINCT quarter) FROM raw.ontario_quarterly_finances").fetchone() == (
        2,
    )


def test_quarterly_finances_must_add_up(con, add_page):
    add_page("quarterly", "2023-24-first-quarter-finances.html", "Q1", finances([], ["999.0", "27.0"]))
    with pytest.raises(ValueError, match=r"plan: ministries add up to 28.0, not 999.0"):
        ontario_pages.load_quarterly_finances(con)


def test_missing_pages_are_skipped(con, raw_dir, capsys):
    for load in ontario_pages.LOADERS.values():
        load(con)
    assert capsys.readouterr().out.count("skipped") == 2
