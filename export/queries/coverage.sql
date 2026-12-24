-- The years each source covers. A year with under 1% of the busiest year's records is a few
-- stray dates, not coverage.
WITH years AS (
    SELECT source, year_start, sum(records) AS records FROM record_days WHERE NOT is_ahead GROUP BY ALL
)
SELECT source, year_start FROM years
QUALIFY records >= 0.01 * max(records) OVER (PARTITION BY source)
ORDER BY source, year_start;
