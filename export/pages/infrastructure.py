"""infrastructure.json, and infrastructure/<government>.json with each government's list.

Every government with rows in core.infrastructure_projects gets its own totals, bars and
list. Governments pay for the same projects, so their figures are never added together.
"""

import json
from datetime import date

from export import headlines as say
from export.common import (
    ROOT,
    answer,
    bar,
    cad,
    iso,
    note,
    ranked,
    share,
    stat,
    table,
    titled,
    whole,
)
from export.config import GOVERNMENTS, LEVEL_LABEL, LEVELS, MAP_POINTS, PROJECT_ROWS, TOP_PROJECTS

CAPITAL = "toronto.capital_budget"


def infrastructure(db):
    projects, refs = project_rows(db)
    wards = db.rows("ward_capital") if db.has("raw.toronto_capital_by_ward") else []
    totals = project_totals(db, refs)
    top = [block for level, rows in projects.items() if (block := top_projects(level, rows, refs[level]))]
    return {
        **answer({"sources": all_refs(refs)}, say.costliest_projects(top)),
        "stats": stats(db, totals, refs, wards),
        "top_projects": top or None,
        "project_totals": totals,
        "project_map": project_map(db, totals),
        "ward_capital": ward_bars(db, wards),
        "notes": notes(totals),
    }


def project_lists(db):
    """One file per government, named by level. Too long to embed in the page."""
    projects, refs = project_rows(db)
    counts = {row["level"]: row["projects"] for row in db.rows("projects_totals")} if projects else {}
    return {
        level: {"projects": project_table(rows, refs[level], counts[level])}
        for level, rows in projects.items()
    }


def project_rows(db):
    """({level: its costliest projects}, {level: its sources}) in the usual order of governments."""
    if not db.has("core.infrastructure_projects"):
        return {}, {}
    db.setup("projects")
    projects, refs = {}, {}
    for row in db.rows("projects", {"limit": PROJECT_ROWS}):
        projects.setdefault(row["level"], []).append(row)
    for row in db.rows("projects_sources"):
        refs.setdefault(row["level"], []).append(db.ref(row["source"], row["as_of"]))
    return {level: projects[level] for level in LEVELS if level in projects}, refs


def all_refs(refs):
    return [ref for level in LEVELS for ref in refs.get(level, [])]


def project_totals(db, refs):
    if not refs:
        return None
    rows = [
        {
            **row,
            "total_cost": cad(row["total_cost"]),
            "government_contribution": cad(row["government_contribution"]),
            "located_share": share(row["located"], row["projects"]),
            "listed": min(row["projects"], PROJECT_ROWS),
        }
        for row in sorted(db.rows("projects_totals"), key=lambda row: LEVELS.index(row["level"]))
    ]
    block = {"headline": None, "rows": rows, "sources": all_refs(refs)}
    return titled(block, say.project_status(block))


def top_projects(level, projects, refs):
    """A government's costliest projects, including those the map cannot show."""
    rows = [row for row in projects if row["total_cost"]][:TOP_PROJECTS]
    titles = [row["title"] for row in rows]
    # Worth saying only where most of the list has locations.
    some_located = any(row["located"] for row in projects)

    def remark(row):
        parts = [row["program"]] if row["program"] and titles.count(row["title"]) > 1 else []
        if some_located and not row["located"]:
            parts.append("No published location, so not on the map")
        return "; ".join(parts) or None

    block = ranked(
        [bar(row["title"], cad(row["total_cost"]), None, remark(row)) for row in rows],
        "cad",
        "Newest list",
        refs,
    )
    if not block:
        return None
    block = {"level": level, **block}
    return titled(block, say.top_projects(block))


def project_map(db, totals):
    """Only projects with a location. Empty, not missing, when no list publishes any."""
    if not totals:
        return None
    rows = [
        {**row, "total_cost": cad(row["total_cost"])}
        for row in db.rows("projects_map", {"limit": MAP_POINTS})
    ]
    rows.sort(key=lambda row: LEVELS.index(row["level"]))
    return {"headline": say.project_locations(totals), "rows": rows, "sources": totals["sources"]}


def project_table(projects, refs, total):
    keys = [
        "project_id",
        "title",
        "category",
        "municipality",
        "province",
        "recipient",
        "status",
    ]
    return table(
        [
            {
                **{key: row[key] for key in keys},
                "start_date": iso(row["start_date"]),
                "end_date": iso(row["end_date"]),
                "total_cost": cad(row["total_cost"]),
                "government_contribution": cad(row["government_contribution"]),
            }
            for row in projects
        ],
        refs,
        total,
    )


def notes(totals):
    rows = totals["rows"] if totals else []
    if len(rows) < 2:
        return []
    shared = [
        f"{row['named_elsewhere']:,} {GOVERNMENTS[row['level']].mid_name}"
        for row in rows
        if row["named_elsewhere"]
    ]
    found = (
        f" {' and '.join(shared)} projects have the same name and municipality as one on another government's list. "
        "Other shared projects go by different names, so the real overlap is probably larger. Names are too "
        "inconsistent to pair every project, so none has been removed."
        if shared
        else ""
    )
    return [
        note(
            "Do not add the lists together",
            f"Governments often pay for the same project, and each lists it with its own count of the cost.{found}",
            "project_totals",
        )
    ]


def stats(db, totals, refs, wards):
    result = []
    for row in totals["rows"] if totals else []:
        level, label, ref = row["level"], LEVEL_LABEL[row["level"]], refs[row["level"]][0]
        result += [
            stat(
                f"{level}_projects", f"{label} projects listed", row["projects"], "count", "Newest list", ref
            ),
            stat(
                f"{level}_cost",
                f"{label} projects, total published cost",
                row["total_cost"],
                "cad",
                "Newest list, all years",
                ref,
            ),
        ]
    if wards:
        year = wards[0]["plan_year"]
        total = sum(row["amount"] or 0 for row in wards)
        city_wide = sum(row["amount"] or 0 for row in wards if not (row["ward_number"] or "").isdigit())
        ref = db.ref(CAPITAL, date(year, 12, 31))
        result += [
            stat("plan", "Toronto ten-year capital plan", cad(total), "cad", f"{year} to {year + 9}", ref),
            stat(
                "city_wide",
                "Of which not tied to a ward",
                round(city_wide / total, 4) if total else None,
                "percent",
                f"{year} to {year + 9}",
                ref,
                wholes=[whole(total, f"{year} to {year + 9}", "toronto")],
            ),
        ]
    return result


def ward_bars(db, wards):
    amounts = {
        int(row["ward_number"]): row["amount"] for row in wards if (row["ward_number"] or "").isdigit()
    }
    if not amounts:
        return None
    year = wards[0]["plan_year"]
    if year < 2019:  # an older plan uses the 44 former wards
        return None
    # The plan has ward numbers only; names come from the City's boundary file.
    shapes = json.loads(
        (ROOT / "web" / "static" / "geo" / "toronto-wards.geojson").read_text(encoding="utf-8")
    )
    names = {int(f["properties"]["code"]): f["properties"]["name"] for f in shapes["features"]}
    city_wide = sum(row["amount"] or 0 for row in wards if not (row["ward_number"] or "").isdigit())
    block = ranked(
        [
            bar(f"{names.get(ward, 'Ward')} ({ward})", cad(amount))
            for ward, amount in sorted(amounts.items(), key=lambda item: (-(item[1] or 0), item[0]))
            if amount
        ],
        "cad",
        f"{year}–{year + 9} capital plan",
        [
            db.ref(
                CAPITAL,
                date(year, 12, 31),
                "Most large projects, such as transit vehicles, water mains and road repair, are labelled “City Wide” "
                "even when the work is in particular places.",
            )
        ],
        apart=bar("Not tied to a ward", cad(city_wide)) if city_wide else None,
    )
    if block:
        total = city_wide + sum(amount or 0 for amount in amounts.values())
        block["wholes"] = [whole(total, f"{year} to {year + 9}", "toronto")]
    return titled(block, say.wards(block))
