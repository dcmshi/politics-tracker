-- The TTC's approved capital budget for each year by the reason the City gives for the work, from the
-- first year of each ten-year plan. Plans before 2019 give no reason, so they are left out.
SELECT make_date(plan_year, 1, 1) AS year_start, category AS reason, sum(year_1::DECIMAL(18, 2)) AS amount
FROM raw.toronto_capital_by_ward
WHERE organization ILIKE $organization AND category IS NOT NULL
GROUP BY ALL ORDER BY year_start, amount DESC, reason;
