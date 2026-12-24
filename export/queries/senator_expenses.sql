-- Senators' expenses over one fiscal year, for those listed in the newest quarter.
SELECT person_name AS name,
    sum(amount) FILTER (category = 'travel' AND period_start BETWEEN $first AND $last) AS travel,
    sum(amount) FILTER (category = 'hospitality' AND period_start BETWEEN $first AND $last) AS hospitality,
    sum(amount) FILTER (category = 'office' AND period_start BETWEEN $first AND $last) AS office_other,
    sum(amount) FILTER (period_start BETWEEN $first AND $last) AS total
FROM core.expenses WHERE role = 'senator'
GROUP BY person_name
HAVING bool_or(period_start = (SELECT max(period_start) FROM core.expenses WHERE role = 'senator'))
ORDER BY total DESC NULLS LAST, name;
