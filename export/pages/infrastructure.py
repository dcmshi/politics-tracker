"""infrastructure.json"""

import json
from datetime import date

from export.common import LEVEL_LABEL, ROOT, cad, iso, source_ref, stat, table

CAPITAL = "toronto.capital_budget"


def infrastructure(db):
    projects = db.rows("projects") if db.has("core.infrastructure_projects") else []
    wards = db.rows("ward_capital") if db.has("raw.toronto_capital_by_ward") else []
    return {
        "stats": stats(db, projects, wards),
        "projects": project_table(db, projects),
        "ward_capital": ward_map(wards),
    }


def project_refs(db):
    from export.sources import SOURCES

    found = db.con.execute(
        "SELECT source, max(try_strptime(regexp_extract(source_file, '(20\\d{6})', 1), '%Y%m%d')::DATE) "
        "FROM core.infrastructure_projects GROUP BY source ORDER BY source"
    ).fetchall()
    return [
        source_ref(name, published)
        if name in SOURCES
        else {"name": name, "url": "", "as_of": None, "caveat": None}
        for name, published in found
    ]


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


def ward_map(wards):
    amounts = {
        int(row["ward_number"]): row["amount"] for row in wards if (row["ward_number"] or "").isdigit()
    }
    if not amounts:
        return None
    # Names and codes come from the site's own boundary file, so they always match the map.
    shapes = json.loads(
        (ROOT / "web" / "static" / "geo" / "toronto-wards.geojson").read_text(encoding="utf-8")
    )
    names = sorted((f["properties"]["code"], f["properties"]["name"]) for f in shapes["features"])
    year = wards[0]["plan_year"]
    if year < 2019:  # an older plan uses the 44 former wards
        return None
    return {
        "geography": "toronto_wards",
        "unit": "cad",
        "period_label": f"{year}–{year + 9} capital plan",
        "areas": [{"code": code, "name": name, "value": cad(amounts.get(int(code)))} for code, name in names],
        "sources": [
            source_ref(
                CAPITAL,
                date(year, 12, 31),
                "Shows only the 10–20% of the plan that is tied to one ward. Most large projects, such as transit "
                "vehicles, water mains and road repair, are labelled “City Wide”.",
            )
        ],
    }
