"""sectors.json"""

from export.common import LEVEL_LABEL, cad, table, time_series, year_end, year_label
from export.pages import spending as sp

LEVELS = ("federal", "ontario", "toronto")


def sectors(db):
    by_sector = sp.sector_years(db)
    if not by_sector:
        return {"comparisons": None, "period_label": "", "table": None}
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
            years = years if any(abs(amount) >= 1e6 for amount in years.values()) else {}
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
    rows.sort(key=lambda row: -size[row["sector"]])
    comparisons.sort(key=lambda item: -size[item["sector"]])
    label = year_label(newest) if newest else ""
    if city_start:
        label = f"{label} (Toronto: {year_label(city_start)})".strip()
    return {
        "comparisons": comparisons,
        "period_label": label,
        "table": table(rows, sp.sector_sources(db, LEVELS, by_sector, real=False)),
    }
