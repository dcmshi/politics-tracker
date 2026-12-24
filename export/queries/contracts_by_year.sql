-- Contracts signed per fiscal year: count, value, and value by award method.
SELECT level, year_start, count(*) AS contracts, sum(value) AS value,
    sum(value) FILTER (procurement_method = 'competitive') AS competitive,
    sum(value) FILTER (procurement_method = 'non_competitive') AS non_competitive,
    sum(value) FILTER (procurement_method = 'unknown') AS unknown,
    count(*) FILTER (procurement_method = 'non_competitive')
        / nullif(count(*) FILTER (procurement_method <> 'unknown'), 0) AS non_competitive_count_share,
    count(*) FILTER (procurement_method = 'unknown') / count(*) AS unknown_count_share
FROM contracts WHERE year_start IS NOT NULL
GROUP BY ALL ORDER BY level, year_start;
