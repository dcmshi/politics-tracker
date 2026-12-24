-- Latest year by job title and sector. Titles with fewer than five listed holders are left
-- out, because they would point to one person's pay.
SELECT job_title, sector, count(*) AS headcount, avg(salary) AS average_salary, count(*) OVER () AS total_rows
FROM salaries WHERE year = $year AND job_title IS NOT NULL
GROUP BY ALL HAVING count(*) >= 5 ORDER BY headcount DESC, job_title, sector LIMIT 2000;
