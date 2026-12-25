"""The TTC's yearly operating statistics, from its web pages.

Each year has a page for the conventional system and one for Wheel-Trans, with small tables of
trips, vehicles, routes and kilometres. Most give the year before too, sometimes revised, so a row
keeps the year of the page it is from. The TTC's and Metrolinx's other reports are PDFs, which no
loader reads.

Held until the TTC agrees to any reuse: see common.shelf.
"""

import re

from parsel import Selector

from ingest.common import first_match, raw_files, shelf, table_from_rows

SOURCE, SITE = "transit_reports.ttc_operating_statistics", "ttc_operating_statistics"
TABLE = "ttc_operating_statistics"
COLUMNS = {
    "page_year": "INTEGER",
    "service": "VARCHAR",  # conventional | wheel_trans
    "table_name": "VARCHAR",
    "item": "VARCHAR",
    "year": "INTEGER",
    "value": "DOUBLE",
    "source_file": "VARCHAR",
}
SERVICES = {"conventional": "conventional", "wheel-trans": "wheel_trans"}
NUMBER = re.compile(r"-?\$?[\d,]*\.?\d+")


def words(node):
    # Notes are marked with stars: "Subway Cars**".
    return " ".join(" ".join(node.css("*::text").getall()).replace("*", " ").split())


def number(text):
    """A printed number, or None for words, a dash or an empty cell."""
    return float(re.sub(r"[$,]", "", text)) if NUMBER.fullmatch(text) else None


def heading(table):
    """The caption, or for a table without one the nearest heading above it."""
    caption = words(table.css("caption")) if table.css("caption") else ""
    above = table.xpath("(preceding::*[self::h2 or self::h3 or self::h4])[last()]")
    return caption or (words(above) if above else "")


def statistics(html, page_year):
    """(table, item, year, value) of every number in the tables of one page."""
    for table in Selector(html).css("table"):
        first, *rows = [[words(cell) for cell in row.css("th, td")] for row in table.css("tr")] or [[]]
        # Columns are years, or one column of the page's own year with another name: "Passengers".
        years = {place: int(cell) for place, cell in enumerate(first) if re.fullmatch(r"(19|20)\d\d", cell)}
        if not years and len(first) == 2:
            years = {1: page_year}
        name = heading(table)
        for row in rows:
            for place, year in years.items():
                value = number(row[place]) if place < len(row) else None
                if value is not None:
                    yield name, row[0], year, value


def load_ttc_operating_statistics(con):
    place = shelf(con, SOURCE, "reports", SITE, raw=[TABLE])
    rows = []
    for path in raw_files("reports", SITE, "*.html"):
        service = next((name for word, name in SERVICES.items() if word in path.name.lower()), None)
        if service:
            year = int(first_match(r"20\d\d", path.name))
            html = path.read_text(encoding="utf-8", errors="replace")
            rows += [[year, service, *row, path.name] for row in statistics(html, year)]
    if not rows:
        print(f"note    {SOURCE}: no pages saved, skipped")
        return
    table_from_rows(con, f"{place.raw}.{TABLE}", COLUMNS, rows)


LOADERS = {"ttc_operating_statistics": load_ttc_operating_statistics}
