-- The Canada Health Transfer to one province ($province; 'Canada' for all), to next year's plan.
-- Finance Canada leaves out one-time additions, so past years can be below what was paid
-- (health_ontario_year.sql). The two are never added.
SELECT make_date(left(fiscal_year, 4)::INTEGER, 4, 1) AS year_start, is_plan, sum(amount) AS amount
FROM raw.federal_major_transfers
WHERE province = $province AND transfer = 'Canada Health Transfer' GROUP BY ALL ORDER BY year_start;
