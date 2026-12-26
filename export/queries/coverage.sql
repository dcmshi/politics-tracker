-- The years each source covers. A year with under 1% of the records of a table's busiest year is a few
-- stray dates, not coverage. Each table counts apart: a registry has far more contacts than registrations.
WITH years AS (
    SELECT source, core_table, year_start, sum(records) AS records FROM record_days WHERE NOT is_ahead GROUP BY ALL
), covered AS (
    FROM years QUALIFY records >= 0.01 * max(records) OVER (PARTITION BY source, core_table)
)
SELECT DISTINCT source, year_start FROM covered ORDER BY source, year_start;
