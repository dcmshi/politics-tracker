"""How long patients wait in Ontario's emergency departments, from Ontario Health's web page.

The page is the only place these are published: there is no file. It shows Ontario by month for
about a year, and the newest month for each hospital that sees enough patients. What the page asks
its own service for when a reader picks another measure is not saved, so for hospitals there is one
measure, the wait for a first assessment.

Held until Ontario Health agrees to any reuse: see common.shelf.
"""

from datetime import datetime

from parsel import Selector

from ingest.common import raw_files, shelf, table_from_rows

SOURCE, SITE = "wait_times.emergency", "ontario_health_emergency"
TABLE = "ontario_emergency_waits"
COLUMNS = {
    "month": "DATE",
    "place": "VARCHAR",  # a hospital, or Ontario
    "patients": "VARCHAR",
    "measure": "VARCHAR",
    "value": "DOUBLE",  # hours, or a share from 0 to 1
    "source_file": "VARCHAR",
}
ALL = "all patients"
FIRST_LOOK = "average hours to first assessment"
# The figures for Ontario in the page's boxes: the first part of each box's name -> the patients.
BOXES = {
    "fourth": "low urgency, not admitted",
    "third": "high urgency, not admitted",
    "second": "admitted",
}


def words(node):
    return " ".join(" ".join(node.css("*::text").getall()).split())


def cells(table):
    """The rows of a table as (name, value), without its heading."""
    rows = [[words(cell) for cell in row.css("td, th")] for row in table.css("tr")]
    return [(name, float(value)) for name, value in rows[1:]]


def waits(html):
    """(month, place, patients, measure, value) of every figure on the page."""
    page = Selector(html)
    newest = datetime.strptime(words(page.css("#surgery-period")), "%B %Y").date()
    (trend,) = [table for table in page.css("table") if words(table.css("thead")) == "Ontario"]
    months = {datetime.strptime(name, "%Y%m").date(): value for name, value in cells(trend)}
    hospitals = dict(cells(page.css("#top-ten-hospitals-table")))
    # The page says Ontario's newest wait three times; if they differ, its parts are of different months.
    if {months[newest], hospitals.pop("Ontario")} != {float(words(page.css("#first-number .numberStyle2")))}:
        raise ValueError("the parts of the page are not all of the same month")
    yield from ((month, "Ontario", ALL, FIRST_LOOK, value) for month, value in months.items())
    yield from ((newest, name, ALL, FIRST_LOOK, value) for name, value in hospitals.items())
    for box, patients in BOXES.items():
        hours = words(page.css(f"#{box}-number .numberStyle2"))
        yield newest, "Ontario", patients, "average hours in the department", float(hours)
        in_time = words(page.css(f"#{box}-side-div .numberStyle2"))
        limit = words(page.css(f"#{box}-side-div .aoda-brown-orange"))
        measure = f"share within the target of {limit} hours"
        yield newest, "Ontario", patients, measure, float(in_time.removesuffix("%")) / 100


def load_emergency(con):
    place = shelf(con, SOURCE, "reports", SITE, raw=[TABLE])
    files = raw_files("reports", SITE, "*.html")
    if not files:
        print(f"note    {SOURCE}: no page saved, skipped")
        return
    rows = [
        [*row, path.name]
        for path in files
        for row in waits(path.read_text(encoding="utf-8", errors="replace"))
    ]
    table_from_rows(con, f"{place.raw}.{TABLE}", COLUMNS, rows)


LOADERS = {"emergency": load_emergency}
