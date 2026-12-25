-- Ontario's largest suppliers of goods and services in the newest year, all ministries together.
-- Spelling variants ("Flextrack Inc", "Flextrack Inc.") are combined; the label is the spelling
-- paid the most.
WITH spellings AS (
    SELECT vendor_key(payee) AS vendor_key, payee, sum(amount) AS spelling_amount
    FROM named_payments
    WHERE source = 'ontario.payments' AND payment_type = 'vendor'
      AND period_start = (SELECT max(period_start) FROM core.payments WHERE source = 'ontario.payments')
    GROUP BY payee
)
SELECT arg_max(payee, (spelling_amount, payee)) AS payee, sum(amount) AS amount,
    count(DISTINCT organization) AS ministries, max(fiscal_year) AS fiscal_year, max(period_end) AS period_end
FROM named_payments JOIN spellings USING (payee)
WHERE source = 'ontario.payments' AND payment_type = 'vendor' AND payee NOT ILIKE 'accounts under%'
  AND period_start = (SELECT max(period_start) FROM core.payments WHERE source = 'ontario.payments')
GROUP BY vendor_key ORDER BY amount DESC, payee LIMIT 15;
