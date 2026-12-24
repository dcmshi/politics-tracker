-- Latest year by employer.
SELECT employer, sector, count(*) AS headcount, sum(salary) AS total_salary, avg(salary) AS average_salary,
    count(*) OVER () AS total_rows
FROM salaries WHERE year = $year AND employer IS NOT NULL
GROUP BY ALL ORDER BY headcount DESC, employer, sector LIMIT 2500;
