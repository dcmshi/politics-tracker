"""infrastructure.json"""

import json
from datetime import date

from export import headlines as say
from export.common import ROOT, any_source_ref, bar, cad, iso, ranked, source_ref, stat, table, titled
from export.config import LEVEL_LABEL, TOP_PROJECTS

CAPITAL = "toronto.capital_budget"


def infrastructure(db):
    projects = db.rows("projects") if db.has("core.infrastructure_projects") else []
    wards = db.rows("ward_capital") if db.has("raw.toronto_capital_by_ward") else []
    top = top_projects(db, projects)
    return {
        "answer": top["headline"] if top else None,
        "stats": stats(db, projects, wards),
        "top_projects": top,
        "projects": project_table(db, projects),
        "ward_capital": ward_bars(wards),
        "notes": [],
    }


def project_refs(db):
    found = db.con.execute(
        "SELECT source, max(try_strptime(regexp_extract(source_file, '(20\\d{6})', 1), '%Y%m%d')::DATE) "
        "FROM core.infrastructure_projects GROUP BY source ORDER BY source"
    ).fetchall()
    return [any_source_ref(name, published) for name, published in found]


def top_projects(db, projects):
    """The costliest projects, including those the map cannot show."""
    rows = [row for row in projects if row["total_cost"]][:TOP_PROJECTS]
    block = ranked(
        [
            bar(
                row["title"],
                cad(row["total_cost"]),
                None,
                None if row["latitude"] is not None else "No published location, so not on the map",
            )
            for row in rows
        ],
        "cad",
        "Newest list",
        project_refs(db) if rows else [],
    )
    return titled(block, say.top_projects(block))


def stats(db, projects, wards):
    result = []
    if projects:
        ref = project_refs(db)[0]
        counts = db.con.execute(
            "SELECT level, count(*) FROM core.infrastructure_projects GROUP BY level ORDER BY level"
        ).fetchall()
        result += [
            stat(
                f"{level}_projects",
                f"{LEVEL_LABEL[level]} projects listed",
                count,
                "count",
                "Newest list",
                ref,
            )
            for level, count in counts
        ]
    if wards:
        year = wards[0]["plan_year"]
        total = sum(row["amount"] or 0 for row in wards)
        city_wide = sum(row["amount"] or 0 for row in wards if not (row["ward_number"] or "").isdigit())
        ref = source_ref(CAPITAL, date(year, 12, 31))
        result += [
            stat("plan", "Toronto ten-year capital plan", cad(total), "cad", f"{year} to {year + 9}", ref),
            stat(
                "city_wide",
                "Of which not tied to a ward",
                round(city_wide / total, 4) if total else None,
                "percent",
                f"{year} to {year + 9}",
                ref,
            ),
        ]
    return result


def project_table(db, projects):
    if not projects:
        return None
    refs = project_refs(db)
    if not any(row["level"] == "federal" for row in projects):
        refs[0]["caveat"] = (
            f"{refs[0]['caveat'] or ''} The federal project list could not be downloaded, so federal projects are missing.".strip()
        )
    if projects[0]["total_rows"] > len(projects):
        refs[0]["caveat"] = (
            f"{refs[0]['caveat'] or ''} The map and table hold the {len(projects):,} projects with the highest published cost; the other "
            f"{projects[0]['total_rows'] - len(projects):,} cost less or publish no cost."
        ).strip()
    keys = ["level", "project_id", "title", "category", "municipality", "latitude", "longitude", "status"]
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
        projects[0]["total_rows"],
    )


def ward_bars(wards):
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
            source_ref(
                CAPITAL,
                date(year, 12, 31),
                "Most large projects, such as transit vehicles, water mains and road repair, are labelled “City Wide” "
                "even when the work is in particular places.",
            )
        ],
        apart=bar("Not tied to a ward", cad(city_wide)) if city_wide else None,
    )
    return titled(block, say.wards(block))
