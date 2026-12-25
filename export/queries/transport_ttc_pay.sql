-- One employer on Ontario's salary disclosure, by year: people paid $100,000 or more, their pay together,
-- and how many would be listed had the line of 1996 kept up with Ontario's prices (as salaries_by_year.sql).
-- $employer is a regular expression, since the name is written several ways.
WITH cpi AS (
    SELECT year(period_date) AS year, avg(value) AS cpi FROM core.reference_series
    WHERE series = 'cpi' AND geography = 'Ontario' GROUP BY ALL
)
SELECT make_date(s.year, 1, 1) AS year_start, count(*) AS listed, sum(salary) AS total_salary,
    count(*) FILTER (salary >= 100000 * c.cpi / b.cpi) AS indexed
FROM core.public_salaries s JOIN cpi c ON c.year = s.year JOIN cpi b ON b.year = 1996
WHERE regexp_matches(employer, $employer, 'i')
GROUP BY s.year ORDER BY year_start;
