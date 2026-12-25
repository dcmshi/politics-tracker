-- What the TTC's newest ten-year capital plan is for, by the City's own names of the work.
SELECT plan_year, project, sum(ten_year_total::DECIMAL(18, 2)) AS amount
FROM raw.toronto_capital_by_ward
WHERE organization ILIKE $organization AND plan_year = (SELECT max(plan_year) FROM raw.toronto_capital_by_ward)
GROUP BY ALL HAVING sum(ten_year_total) > 0 ORDER BY amount DESC, project;
