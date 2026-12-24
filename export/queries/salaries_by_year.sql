-- Ontario salary disclosure per year. "indexed" counts people above $100,000 of 1996
-- purchasing power in that year's dollars (Ontario consumer prices, yearly average).
WITH cpi AS (
    SELECT year(period_date) AS year, avg(value) AS cpi FROM core.reference_series
    WHERE series = 'cpi' AND geography = 'Ontario' GROUP BY ALL
)
SELECT s.year, count(*) AS listed, sum(salary) AS total_salary,
    any_value(100000 * c.cpi / b.cpi) AS indexed_threshold,
    count(*) FILTER (salary >= 100000 * c.cpi / b.cpi) AS indexed
FROM core.public_salaries s JOIN cpi c ON c.year = s.year JOIN cpi b ON b.year = 1996
GROUP BY s.year ORDER BY s.year;
