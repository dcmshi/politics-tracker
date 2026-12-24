-- Payments to named payees in each level's newest year (Ontario Public Accounts when loaded;
-- Toronto consultants). These are payments, not contract values.
SELECT fiscal_year, organization, payee, payment_type, sum(amount) AS amount,
    count(*) OVER () AS total_rows
FROM core.payments
WHERE level = $level AND payee IS NOT NULL
  AND period_start = (SELECT max(period_start) FROM core.payments WHERE level = $level)
GROUP BY ALL HAVING sum(amount) > 0 ORDER BY amount DESC, payee, organization LIMIT 1000;
