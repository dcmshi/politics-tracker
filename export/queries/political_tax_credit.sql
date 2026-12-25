-- What the federal tax credit for political contributions is estimated to cost, by tax year.
SELECT period_start AS year_start, measure = 'planned' AS is_projection, sum(amount) AS amount
FROM core.finances
WHERE source = 'federal_finances.tax_expenditures' AND item = $credit AND is_total
GROUP BY ALL ORDER BY year_start, is_projection;
