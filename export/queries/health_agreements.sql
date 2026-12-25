-- What federal health departments paid the Government of Ontario under each health program or
-- agreement (home care, mental health, shared priorities, drugs), by year. Not part of the Canada
-- Health Transfer, which Finance pays. Programs are renamed, so one agreement can have several names.
SELECT make_date(year(period_start), 4, 1) AS year_start, organization, program, sum(amount) AS amount
FROM core.payments
WHERE source = 'public_accounts.transfer_payments' AND payee ILIKE 'government of ontario%'
  AND (organization ILIKE '%health%')
GROUP BY ALL HAVING sum(amount) <> 0 ORDER BY year_start, amount DESC, organization, program;
