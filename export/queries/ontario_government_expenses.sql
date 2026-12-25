-- Ontario travel, meal and hospitality claims by ministry, role and fiscal year.
SELECT year(period_start - INTERVAL 3 MONTH) AS start_year, organization, role,
    sum(amount) FILTER (category = 'travel') AS travel,
    sum(amount) FILTER (category = 'hospitality') AS hospitality,
    sum(amount) FILTER (category = 'other') AS other, sum(amount) AS total
FROM core.expenses WHERE source = 'disclosures.ontario_expenses'
GROUP BY ALL ORDER BY start_year, organization, role;
