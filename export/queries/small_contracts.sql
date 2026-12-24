-- Federal purchases of $10,000 and under by department, in the newest year that nearly every
-- reporting department has published. A file with no usable year counts in none.
WITH reported AS (
    SELECT year, count(DISTINCT owner_org) AS departments FROM raw.federal_small_contracts WHERE year IS NOT NULL GROUP BY year
)
SELECT make_date(year, 1, 1) AS year_start, organization, sum(number)::BIGINT AS contracts,
    coalesce(sum(number) FILTER (kind = 'acquisition_card'), 0)::BIGINT AS cards,
    sum(original_value) + coalesce(sum(amendment_value), 0) AS amount
FROM raw.federal_small_contracts
WHERE year = (SELECT max(year) FROM reported WHERE departments >= 0.8 * (SELECT max(departments) FROM reported))
GROUP BY year, organization HAVING sum(number) > 0 ORDER BY amount DESC, organization;
