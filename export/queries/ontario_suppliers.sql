-- Ontario's largest suppliers of goods and services in the newest year, all ministries together.
SELECT payee, sum(amount) AS amount, count(DISTINCT organization) AS ministries, any_value(fiscal_year) AS fiscal_year,
    any_value(period_end) AS period_end
FROM core.payments
WHERE source = 'ontario.payments' AND payment_type = 'vendor' AND payee NOT ILIKE 'accounts under%'
  AND period_start = (SELECT max(period_start) FROM core.payments WHERE source = 'ontario.payments')
GROUP BY payee ORDER BY amount DESC, payee LIMIT 15;
