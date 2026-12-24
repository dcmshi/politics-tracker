"""about.json"""

import re

from export.common import ROOT, iso
from export.sources import SOURCES

LEVELS = {"federal": "federal", "parliament": "federal", "ontario": "ontario", "toronto": "toronto"}
# Loaders named after a module that covers several governments.
LEVEL_OF = {
    "legislatures.senate_expenses": "federal",
    "legislatures.ola_bills": "ontario",
    "legislatures.ola_votes": "ontario",
    "legislatures.mpp_expenses": "ontario",
    "legislatures.fir_toronto": "toronto",
}


def about(db):
    return {"sources": loaded_sources(db), "unavailable": access_issues()}


def loaded_sources(db):
    rows = []
    for row in db.rows("source_status"):
        info = SOURCES.get(row["source"], {})
        rows.append(
            {
                "source": row["source"],
                "name": info.get("name", row["source"]),
                "level": LEVEL_OF.get(row["source"], LEVELS.get(row["source"].split(".")[0])),
                "core_table": row["core_table"].removeprefix("core."),
                "granularity": info.get("granularity", ""),
                "licence": info.get("licence"),
                "row_count": row["row_count"],
                "data_through": iso(row["data_through"]),
                "loaded_at": iso(row["loaded_at"]),
                "caveat": info.get("caveat"),
                "url": info.get("url", ""),
            }
        )
    order = {"federal": 0, "ontario": 1, "toronto": 2, None: 3}
    return sorted(rows, key=lambda row: (order[row["level"]], row["name"], row["core_table"])) or None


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
