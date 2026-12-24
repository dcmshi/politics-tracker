"""The sector map: which rule wins, and whether the seed files are well formed."""

import csv
from collections import Counter
from datetime import date

import pytest

from ingest import sectors
from ingest.common import SCHEMA_SQL

SEEDS = SCHEMA_SQL.with_name("seeds")


def seed_rows(name):
    with open(SEEDS / name, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


@pytest.fixture
def assign(con):
    """Apply the sector map to (level, organization, program) rows; returns their sectors in order."""

    def run(*rows, source="test"):
        con.executemany(
            "INSERT INTO core.spending (level, source, period_start, period_end, grain, organization, program,"
            " measure, amount, fiscal_year) VALUES (?, ?, '2024-04-01', '2025-03-31', 'year', ?, ?, 'actual', 1, ?)",
            [
                (level, source, organization, program, str(n))
                for n, (level, organization, program) in enumerate(rows)
            ],
        )
        sectors.apply(con)
        found = con.execute("SELECT sector FROM core.spending ORDER BY fiscal_year::INTEGER").fetchall()
        return [sector for (sector,) in found]

    return run


@pytest.fixture
def small_map(tmp_path, monkeypatch):
    seed = tmp_path / "map.csv"
    seed.write_text(
        "level,organization_pattern,program_pattern,sector,note\n"
        "federal,%Parks%,,Environment,\n"
        "federal,%Parks and Recreation Agency%,,Culture and recreation,\n"
        "federal,%Parks%,%Road%,Transportation and infrastructure,\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(sectors, "SEED", seed)
    return seed


def test_precedence(small_map, assign):
    assert assign(
        ("federal", "Parks Canada", "Trails"),
        ("federal", "Parks and Recreation Agency", None),  # the longer pattern wins
        ("federal", "Parks and Recreation Agency", "Road repair"),  # a program rule beats both
        ("federal", "Unknown Agency", "Road repair"),
        ("ontario", "Parks Canada", "Trails"),  # rules hold for one level only
        ("federal", None, "Road repair"),
    ) == ["Environment", "Culture and recreation", "Transportation and infrastructure", None, None, None]


def test_edited_map_corrects_rows_mapped_earlier(small_map, assign, con):
    assert assign(("federal", "Parks Canada", None)) == ["Environment"]
    small_map.write_text(
        small_map.read_text(encoding="utf-8").replace("Environment", "Other"), encoding="utf-8"
    )
    sectors.apply(con)
    assert con.execute("SELECT sector FROM core.spending").fetchall() == [("Other",)]


def test_sectors_set_by_the_reference_loaders_are_kept(small_map, con):
    con.execute(
        "INSERT INTO core.spending (level, source, period_start, period_end, grain, organization, sector, measure)"
        " VALUES ('federal', 'reference.cofog', ?, ?, 'year', 'Parks Canada', 'Defence', 'actual')",
        [date(2024, 1, 1), date(2024, 12, 31)],
    )
    sectors.apply(con)
    assert con.execute("SELECT sector FROM core.spending").fetchall() == [("Defence",)]


def test_unknown_sector_is_rejected(small_map, con):
    small_map.write_text(
        "level,organization_pattern,program_pattern,sector,note\nfederal,%X%,,Helth,\n", encoding="utf-8"
    )
    with pytest.raises(ValueError, match="Helth"):
        sectors.apply(con)


def test_ontario_sport_rule_does_not_capture_transportation(assign):
    """'Transportation' contains 'sport', which once put the ministry under culture."""
    assert assign(
        ("ontario", "Transportation", "Provincial Highways"),
        ("ontario", "Ministry of Transportation", None),
        ("ontario", "Ministry of Tourism, Culture and Sport", None),
    ) == ["Transportation and infrastructure", "Transportation and infrastructure", "Culture and recreation"]


def test_sector_map_is_well_formed():
    rows = seed_rows("sector_map.csv")
    known = {name for name, *_ in sectors.SECTORS}
    assert set(rows[0]) == {"level", "organization_pattern", "program_pattern", "sector", "note"}
    for number, row in enumerate(rows, start=2):
        # An unquoted comma would shift the cells or leave extra ones under None.
        assert None not in row and None not in row.values(), f"line {number}: wrong number of cells"
        assert row["level"] in {"federal", "ontario", "toronto"}, f"line {number}"
        assert row["sector"] in known, f"line {number}"
        assert row["organization_pattern"].strip(), f"line {number}"


def test_sector_map_has_no_duplicate_rules():
    # ILIKE ignores case, so rules differing only in case are duplicates too.
    rules = Counter(
        (r["level"], r["organization_pattern"].lower(), r["program_pattern"].lower())
        for r in seed_rows("sector_map.csv")
    )
    assert [rule for rule, count in rules.items() if count > 1] == []


def test_politician_pay_is_well_formed():
    rows = seed_rows("politician_pay.csv")
    assert set(rows[0]) == {"level", "role", "effective_date", "annual_salary", "source_url", "note"}
    for row in rows:
        assert None not in row and None not in row.values(), row
        assert row["level"] in {"federal", "ontario", "toronto"}
        date.fromisoformat(row["effective_date"])
        assert float(row["annual_salary"]) > 0
        assert row["source_url"].startswith("https://")
    keys = Counter((r["level"], r["role"], r["effective_date"]) for r in rows)
    assert max(keys.values()) == 1
