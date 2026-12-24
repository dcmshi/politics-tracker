-- Toronto: paid to consultants per year, operating and capital together.
SELECT period_start AS year_start, sum(amount) AS amount
FROM core.payments WHERE source = 'toronto.consulting' GROUP BY ALL ORDER BY year_start;
