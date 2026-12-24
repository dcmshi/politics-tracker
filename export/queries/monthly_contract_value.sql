-- Contract value signed per month.
SELECT level, date_trunc('month', contract_date)::DATE AS month, sum(value) AS value
FROM contracts WHERE contract_date >= DATE '2017-04-01'
GROUP BY ALL ORDER BY level, month;
