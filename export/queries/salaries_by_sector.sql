-- Headcount and pay per year and sector.
SELECT year, sector, count(*) AS headcount, sum(salary) AS total_salary, avg(salary) AS average_salary
FROM salaries GROUP BY ALL ORDER BY year DESC, headcount DESC, sector;
