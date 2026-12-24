"""The Ontario salary disclosure ("Sunshine List") section of ontario.json.

Pay is shown by sector, employer and job title only. There is deliberately no list of
people: names are public, but ranking them says nothing about how money is managed.
"""

from datetime import date

from export import headlines as say
from export.common import bar, cad, ranked, source_ref, stat, table, time_series, titled, year_ranges
from export.config import PAY_BAND, PAY_TOP_CODE
from export.sources import SOURCES

SOURCE = "ontario.public_salaries"
FIRST_YEAR = 1996
# The line the law sets.
THRESHOLD = 100_000


def public_salaries(db):
    if not db.has("core.public_salaries"):
        return None
    years = {row["year"]: row for row in db.rows("salaries_by_year")}
    if not years or not db.deflator.base_year:
        return None
    db.setup("salary_sectors")
    latest, base = max(years), db.deflator.base_year
    missing = [year for year in range(FIRST_YEAR, latest) if year not in years]
    end = date(latest, 12, 31)
    gaps = f" Years not loaded yet: {year_ranges(missing)}." if missing else ""
    source = source_ref(SOURCE, end, SOURCES[SOURCE]["caveat"] + gaps)
    factor = {
        year: db.deflator.factor("ontario", day(year), date(year, 12, 31)) for year in {FIRST_YEAR, *years}
    }

    by_sector = db.rows("salaries_by_sector")
    employers = db.rows("salaries_employers", {"year": latest})
    jobs = db.rows("salaries_jobs", {"year": latest})
    now, before = years[latest], years.get(latest - 1, {})
    label, prior = str(latest), str(latest - 1)

    sizes = {row["sector"]: row["headcount"] for row in by_sector if row["year"] == latest}
    biggest = sorted(sizes, key=lambda name: (-sizes[name], name))[:8]
    sector_lines = [
        (
            f"employer_group_{i + 1}",
            name,
            "ontario",
            {day(row["year"]): row["headcount"] for row in by_sector if row["sector"] == name},
        )
        for i, name in enumerate(biggest)
    ]
    headcount = time_series(
        [
            (
                "listed",
                "Paid $100,000 or more",
                "ontario",
                {day(year): row["listed"] for year, row in years.items()},
            ),
            (
                "indexed",
                f"Paid $100,000 or more in {FIRST_YEAR} buying power",
                "ontario",
                {day(year): row["indexed"] for year, row in years.items()},
            ),
        ],
        "year",
        "count",
        [source],
    )
    groups = time_series(sector_lines, "year", "count", [source])
    top = ranked(
        [bar(row["employer"], row["headcount"], None, row["sector"]) for row in employers[:15]],
        "count",
        label,
        [source],
    )
    return {
        "latest_year": latest,
        "real_base_year": base,
        "threshold_today": cad(THRESHOLD * factor[FIRST_YEAR]),
        "stats": [
            stat(
                "listed",
                "People paid $100,000 or more",
                now["listed"],
                "count",
                label,
                source,
                before.get("listed"),
                prior,
            ),
            stat(
                "indexed",
                "Would be listed if the line had kept up with prices",
                now["indexed"],
                "count",
                f"{label}, above ${cad(now['indexed_threshold']):,}",
                source,
                before.get("indexed"),
                prior,
            ),
            stat(
                "total",
                "Total pay of people on the list",
                cad(now["total_salary"]),
                "cad",
                label,
                source,
                cad(before.get("total_salary")),
                prior,
            ),
        ],
        "headcount": titled(headcount, say.listed(headcount)),
        "pay_distribution": pay_distribution(db, years, source),
        "headcount_by_sector": titled(groups, say.largest_line(groups, "on the list")),
        "top_employers": titled(
            top, say.top_bar(top, "{name} has {value} people on the {period} list, the most of any employer")
        ),
        "by_sector": table(
            [
                {
                    "year": row["year"],
                    "sector": row["sector"],
                    "headcount": row["headcount"],
                    "total_salary": cad(row["total_salary"]),
                    "average_salary": cad(row["average_salary"]),
                    "average_salary_real": cad(row["average_salary"] * factor[row["year"]])
                    if factor[row["year"]]
                    else None,
                }
                for row in by_sector
            ],
            [source],
        ),
        "employers": table(
            [
                {
                    "employer": row["employer"],
                    "sector": row["sector"],
                    "headcount": row["headcount"],
                    "total_salary": cad(row["total_salary"]),
                    "average_salary": cad(row["average_salary"]),
                }
                for row in employers
            ],
            [source],
            employers[0]["total_rows"],
        ),
        "job_titles": table(
            [
                {
                    "job_title": row["job_title"],
                    "sector": row["sector"],
                    "headcount": row["headcount"],
                    "average_salary": cad(row["average_salary"]),
                }
                for row in jobs
            ],
            [
                source_ref(
                    SOURCE,
                    end,
                    "Titles as published, so one job can appear under several spellings. Titles held "
                    "by fewer than five listed people are left out.",
                )
            ],
            jobs[0]["total_rows"] if jobs else 0,
        ),
    }


def pay_distribution(db, years, source):
    """People per pay band and year, with the threshold as it would be after inflation."""
    bands = (PAY_TOP_CODE - THRESHOLD) // PAY_BAND + 1
    counts = {year: [0] * bands for year in years}
    params = {"floor": THRESHOLD, "width": PAY_BAND, "last": bands - 1}
    for row in db.rows("salaries_histogram", params):
        if row["year"] in counts:
            counts[row["year"]][row["band"]] = row["people"]
    block = {
        "headline": None,
        "bin_start": THRESHOLD,
        "bin_width": PAY_BAND,
        "top_code": PAY_TOP_CODE,
        "years": [
            {
                "year": year,
                "headcount": row["listed"],
                "indexed_threshold": cad(row["indexed_threshold"]),
                "indexed": row["indexed"],
                "bins": counts[year],
            }
            for year, row in sorted(years.items())
        ],
        "sources": [source],
    }
    return titled(block, say.pay_distribution(block))


def day(year):
    return date(year, 1, 1)
