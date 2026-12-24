"""sectors.json"""

from export import headlines as say
from export.common import cad, note, time_series, titled, year_end, year_label
from export.config import GOVERNMENTS, LEVEL_LABEL, LEVELS
from export.pages import spending as sp

NOTES = [
    note(
        "Do not add the three governments together",
        "A federal health transfer appears again when Ontario spends it. All figures are actual spending.",
    ),
]


def sectors(db):
    by_sector = sp.sector_years(db)
    if not by_sector:
        return {
            "answer": None,
            "by_government": None,
            "panel_headlines": {},
            "comparisons": None,
            "notes": NOTES,
        }
    national = [years for level in ("federal", "ontario") for years in by_sector.get(level, {}).values()]
    newest = max((max(years) for years in national), default=None)
    city_start = None
    if "toronto" in by_sector:
        city_years = {start for years in by_sector["toronto"].values() for start in years}
        # The city year that matches the others.
        city_start = (
            newest.replace(month=1) if newest and newest.replace(month=1) in city_years else max(city_years)
        )
    start = {"federal": newest, "ontario": newest, "toronto": city_start}

    rows, comparisons = [], []
    for name, key in db.sectors.items():
        row = {"sector": key, "label": name}
        lines = []
        for level in LEVELS:
            years = by_sector.get(level, {}).get(name, {})
            # Ontario's few thousand dollars for defence are not worth a line.
            years = years if any(abs(amount) >= sp.MIN_SECTOR for amount in years.values()) else {}
            amount = years.get(start[level]) if years else None
            row[level] = cad(amount)
            row[f"{level}_per_capita"] = (
                None
                if amount is None
                else cad(
                    db.deflator.per_person(amount, level, start[level], year_end(start[level]), real=False)
                )
            )
            if years:
                lines.append((level, LEVEL_LABEL[level], level, sp.chart_years(db, level, name, years)))
        if lines:
            rows.append(row)
            levels = [level for _, _, level, _ in lines]
            comparisons.append(
                {
                    "sector": key,
                    "label": name,
                    "series": time_series(
                        lines,
                        "year",
                        "cad",
                        sp.sector_sources(
                            db, levels, by_sector, housing="line" if name == sp.HOUSING_SECTOR else None
                        ),
                        db,
                    ),
                }
            )
    size = {row["sector"]: max(row[level] or 0 for level in LEVELS) for row in rows}
    rows.sort(key=lambda row: (-size[row["sector"]], row["sector"]))
    comparisons.sort(key=lambda item: (-size[item["sector"]], item["sector"]))
    label = year_label(newest) if newest else ""
    if city_start:
        label = f"{label} (Toronto: {year_label(city_start)})".strip()
    for item in comparisons:
        item["series"] = titled(item["series"], say.levels_trend(item["series"]))
    block = None
    if rows:
        block = {
            "headline": None,
            "period_label": label,
            "rows": rows,
            "sources": sp.sector_sources(db, LEVELS, by_sector, real=False),
        }
        block = titled(block, say.sectors(block))
    return {
        "answer": block["headline"] if block else None,
        "by_government": block,
        "panel_headlines": {level: mover(db, level, by_sector) for level in LEVELS if level in by_sector},
        "comparisons": comparisons,
        "notes": NOTES,
    }


def mover(db, level, by_sector):
    """Which sector's spending per person changed most in one government."""
    lines = [
        (db.sectors[name], name, level, sp.chart_years(db, level, name, years))
        for name, years in by_sector[level].items()
        if any(abs(amount) >= sp.MIN_SECTOR for amount in years.values())
    ]
    block = time_series(lines, "year", "cad", [], db)
    return say.biggest_mover(block, f"{GOVERNMENTS[level].mid_name} spending")
