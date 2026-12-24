"""One sector list for the whole dashboard, and the step that applies it.

Every organization (and, where one organization spans several sectors, every
program) is matched to a sector by the patterns in seeds/sector_map.csv.
``apply`` runs after all loaders. ``unmapped`` lists what is still missing:

    uv run python -m ingest.sectors [database file]
"""

import sys
from pathlib import Path

from ingest.common import connect, sql_path

SEED = Path(__file__).with_name("seeds") / "sector_map.csv"

# (name, definition, function codes in StatCan's CCOFOG). The spending-by-
# function data uses the same names; see FUNCTION_SECTORS in reference.py.
SECTORS = [
    ("Health", "Hospitals, doctors, drugs, long-term care homes and public health.", "707"),
    ("Education", "Schools, colleges, universities, student aid and grants to those institutions.", "709"),
    (
        "Social services and housing",
        "Pensions and income support, employment insurance, child care, shelters, housing, "
        "and services for Indigenous communities, veterans and newcomers.",
        "710, 706",
    ),
    (
        "Transportation and infrastructure",
        "Roads, transit, rail, air, ports and public works. In the by-function data this money "
        "is inside Economy and jobs, because Ontario's share is not published separately.",
        "7045",
    ),
    ("Public safety and justice", "Police, fire, courts, prisons, border and emergency management.", "703"),
    ("Defence", "Armed forces, military equipment and military aid.", "702"),
    (
        "Environment",
        "Climate, parks and conservation, waste, water and wastewater, and carbon rebates.",
        "705",
    ),
    (
        "Economy and jobs",
        "Business support, energy, farming, fishing, natural resources, research, job training "
        "and labour rules. In the by-function data it also contains transport.",
        "704",
    ),
    ("Culture and recreation", "Arts, broadcasting, libraries, sport, recreation and tourism.", "708"),
    (
        "General government",
        "Legislatures, tax collection, central agencies, foreign affairs and aid, shared services, "
        "and general-purpose transfers to other governments such as equalization.",
        "701 except 7017",
    ),
    ("Debt charges", "Interest and other costs of public debt.", "7017"),
    ("Other", "Contingency funds and amounts that belong to no single sector.", ""),
]

# Spending by function arrives with its sector already set.
OWN_SECTOR_SOURCES = "source LIKE 'reference.%'"


def load_sector_tables(con):
    """Replace core.sectors and core.sector_map with the lists kept in this repo."""
    con.execute(
        "CREATE OR REPLACE TABLE core.sectors ("
        "sector VARCHAR, description VARCHAR, function_codes VARCHAR, sort_order INTEGER)"
    )
    con.executemany(
        "INSERT INTO core.sectors VALUES (?, ?, nullif(?, ''), ?)",
        [(*row, order) for order, row in enumerate(SECTORS, start=1)],
    )
    con.execute("DELETE FROM core.sector_map")
    # The seed's "note" column (caveats) has no place in the table.
    con.execute(f"""
        INSERT INTO core.sector_map BY NAME
        SELECT level, organization_pattern, program_pattern, sector
        FROM read_csv({sql_path(SEED)}, header = true, all_varchar = true, quote = '"', delim = ',')
    """)
    unknown = con.execute(
        "SELECT DISTINCT sector FROM core.sector_map WHERE sector NOT IN (SELECT sector FROM core.sectors)"
    ).fetchall()
    if unknown:
        raise ValueError(f"sector_map.csv uses unknown sectors: {unknown}")


def apply(con):
    """Load the map, set core.spending.sector, print the share of dollars mapped."""
    load_sector_tables(con)
    # Clear earlier results first, so an edited map also corrects old rows.
    con.execute(
        f"UPDATE core.spending SET sector = NULL WHERE sector IS NOT NULL AND NOT ({OWN_SECTOR_SOURCES})"
    )
    # A rule naming a program beats one naming only the organization; after
    # that the longer pattern (wildcards not counted) wins.
    con.execute("""
        CREATE OR REPLACE TEMP TABLE sector_matches AS
        SELECT s.level, s.organization, s.program,
               arg_max(m.sector, (m.program_pattern IS NOT NULL,
                                  length(replace(coalesce(m.program_pattern, ''), '%', '')),
                                  length(replace(m.organization_pattern, '%', '')),
                                  m.sector)) AS sector
        FROM (SELECT DISTINCT level, organization, program FROM core.spending WHERE sector IS NULL) AS s
        JOIN core.sector_map AS m
          ON m.level = s.level
         AND s.organization ILIKE m.organization_pattern
         AND (m.program_pattern IS NULL OR s.program ILIKE m.program_pattern)
        GROUP BY ALL
    """)
    con.execute("""
        UPDATE core.spending AS s SET sector = m.sector
        FROM sector_matches AS m
        WHERE s.sector IS NULL AND s.level = m.level AND s.organization = m.organization
          AND s.program IS NOT DISTINCT FROM m.program
    """)
    con.execute("DROP TABLE sector_matches")
    print_coverage(con)


def print_coverage(con):
    """Per level: share of dollars mapped, ignoring rows with no organization.

    Dollars are absolute amounts, so that refunds do not cancel spending.
    """
    rows = con.execute(f"""
        SELECT level,
               coalesce(sum(abs(amount)) FILTER (organization IS NOT NULL AND sector IS NOT NULL), 0)
                   / sum(abs(amount)) FILTER (organization IS NOT NULL),
               count(DISTINCT organization) FILTER (sector IS NULL),
               count(*) FILTER (organization IS NULL)
        FROM core.spending WHERE NOT ({OWN_SECTOR_SOURCES})
        GROUP BY level ORDER BY level
    """).fetchall()
    for level, share, missing, no_organization in rows:
        parts = []
        if share is not None:
            parts.append(f"{share:.1%} of dollars mapped, {missing} organizations with unmapped rows")
        if no_organization:
            parts.append(f"{no_organization} rows name no organization and cannot be mapped")
        print(f"sectors {level}: " + "; ".join(parts))


def unmapped(con, limit=50):
    """Largest organizations with unmapped spending: (level, organization, dollars, rows)."""
    return con.execute(
        """
        SELECT level, organization, sum(abs(amount)) AS dollars, count(*) AS row_count
        FROM core.spending WHERE sector IS NULL AND organization IS NOT NULL
        GROUP BY level, organization ORDER BY dollars DESC NULLS LAST LIMIT ?
    """,
        [limit],
    ).fetchall()


if __name__ == "__main__":
    connection = connect(sys.argv[1] if len(sys.argv) > 1 else None)
    apply(connection)
    for level, organization, dollars, row_count in unmapped(connection):
        print(f"{level:8} {dollars / 1e6:14,.1f}M {row_count:7} rows  {organization}")
