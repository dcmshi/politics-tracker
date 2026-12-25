-- Ontario travel, meal and hospitality claims by ministry, role and fiscal year.
SELECT year(period_start - INTERVAL 3 MONTH) AS start_year, organization, role,
    sum(amount) FILTER (category = 'travel') AS travel,
    sum(amount) FILTER (category = 'hospitality') AS hospitality,
    sum(amount) FILTER (category = 'other') AS other, sum(amount) AS total,
    min(period_start) AS first_day, max(period_start) AS last_day
FROM core.expenses WHERE source = 'disclosures.ontario_expenses'
GROUP BY ALL ORDER BY start_year, organization, role;
