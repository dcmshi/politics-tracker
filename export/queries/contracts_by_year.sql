-- Contracts signed per fiscal year and award method: count and value.
SELECT level, year_start, procurement_method AS method, count(*) AS contracts, coalesce(sum(value), 0) AS value
FROM contracts WHERE year_start IS NOT NULL
GROUP BY ALL ORDER BY level, year_start, method;
