-- Payments to named payees in each level's newest year: Ontario's Public Accounts (cash
-- paid) or Toronto's consultants. "Accounts Under $50,000" lines are totals for unnamed
-- payees and are left out. These are payments, not contract values.
SELECT fiscal_year, replace(replace(organization, ' Of ', ' of '), ' And ', ' and ') AS organization,
    payee, payment_type, sum(amount) AS amount, count(*) OVER () AS total_rows
FROM named_payments
WHERE level = $level AND payee IS NOT NULL AND payee NOT ILIKE 'accounts under%'
  AND period_start = (SELECT max(period_start) FROM core.payments WHERE level = $level)
GROUP BY ALL HAVING sum(amount) > 0 ORDER BY amount DESC, payee, organization, payment_type LIMIT 1000;
