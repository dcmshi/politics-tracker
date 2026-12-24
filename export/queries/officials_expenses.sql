-- Travel and hospitality of ministers, their staff and senior officials, by department and
-- fiscal year. Empty until those two federal files are loaded.
SELECT year(period_start - INTERVAL 3 MONTH) AS start_year, organization, role,
    sum(amount) FILTER (category = 'travel') AS travel,
    sum(amount) FILTER (category = 'hospitality') AS hospitality, count(*) AS claims
FROM core.expenses
WHERE level = 'federal' AND source <> 'parliament.commons_expenses' AND role IS NOT NULL AND period_start IS NOT NULL
GROUP BY ALL
ORDER BY start_year DESC, coalesce(travel, 0) + coalesce(hospitality, 0) DESC, organization, role LIMIT 1500;
