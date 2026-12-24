-- Development charges collected less refunds, by year.
SELECT date_trunc('year', period_start)::DATE AS year_start, sum(amount) AS amount
FROM core.spending WHERE source = 'toronto.development_charges'
GROUP BY ALL ORDER BY year_start;
