"""about.json"""

import re

from export.common import ROOT, iso, year_ranges
from export.config import LEVELS
from export.counts import all_ways
from export.sources import BASES, DERIVED, SOURCES, attribution, licence_rows


def about(db):
    sources = loaded_sources(db)
    return {
        "counting": all_ways(db),
        "sources": sources,
        "licences": licence_rows({row["licence"] for row in sources or []}) or None,
        "unavailable": access_issues(),
    }


def loaded_sources(db):
    db.setup("record_days")
    rows = []
    for row in db.rows("source_status"):
        if row["source"] in DERIVED:
            continue
        row["data_through"] = db.reached(row["data_through"])
        info = SOURCES.get(row["source"], {})
        rows.append(
            {
                "source": row["source"],
                "name": info.get("name", row["source"]),
                "level": info.get("level"),
                "core_table": row["core_table"].removeprefix("core."),
                "granularity": info.get("granularity", ""),
                "licence": info.get("licence"),
                "attribution": attribution(
                    info.get("licence"), info.get("name", row["source"]), iso(row["data_through"])
                ),
                "row_count": row["row_count"],
                "covers": year_ranges(db.coverage.get(row["source"], [])) or None,
                "data_through": iso(row["data_through"]),
                "dated_ahead": row["dated_ahead"],
                "loaded_at": iso(row["loaded_at"]),
                "counted_as": BASES[info["basis"]].label if info.get("basis") else None,
                "caveat": db.fill(" ".join(filter(None, [info.get("caveat"), info.get("always")]))) or None,
                "url": info.get("url", ""),
            }
        )
    order = [*LEVELS, None]
    return sorted(rows, key=lambda row: (order.index(row["level"]), row["name"], row["core_table"])) or None


def access_issues():
    """Sources still missing, from the first table of ACCESS_LOG.md.

    Rows marked "workaround" are left out: that data was fetched another way. The log's "next
    step" column holds notes to ourselves and is not published.
    """
    path = ROOT / "ACCESS_LOG.md"
    if not path.exists():
        return None
    rows, header = [], None
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = (
            [cell.strip() for cell in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
            if line.startswith("|")
            else None
        )
        if not cells:
            if header:
                break  # end of the first table
            continue
        if header is None:
            header = [cell.lower() for cell in cells]
        elif not set("".join(cells)) <= set("-: "):
            row = dict(zip(header, cells, strict=False))
            if row.get("status", "").lower() != "workaround":
                checked = re.fullmatch(r"\d{4}-\d{2}-\d{2}", row.get("checked", ""))
                rows.append(
                    {
                        "source": plain(row.get("source", "")),
                        "level": plain(row.get("level", "")),
                        "status": plain(row.get("status", "")),
                        "reason": plain(row.get("what happened", "")),
                        "checked": checked[0] if checked else None,
                    }
                )
    return rows or None


def plain(text):
    """Markdown to plain text."""
    return (
        re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text).replace("`", "").replace("**", "").replace("\\|", "|")
    )
