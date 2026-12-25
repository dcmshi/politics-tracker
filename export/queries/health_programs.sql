-- Ontario's health and long-term care programs: the plan at the start of the year and the spending, as the
-- Financial Accountability Office counts them. Its count widened in 2024-25 (BREAKS in config.py).
SELECT year_start, organization, program, sum(budget) AS budget, sum(actual) AS actual, bool_and(is_complete) AS is_complete
FROM annual_spending WHERE source = 'ontario.fao_spending' AND sector = 'Health'
GROUP BY ALL ORDER BY year_start, actual DESC NULLS LAST, organization, program;
