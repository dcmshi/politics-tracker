-- What governments paid parties and candidates: the federal quarterly allowance and election costs paid
-- back, from the Public Accounts, and Ontario's payments to parties by name.
SELECT level, period_start AS year_start, CASE WHEN level = 'ontario' THEN 'parties'
        WHEN program ILIKE '%allowance%' THEN 'allowance' ELSE 'election_costs' END AS kind,
    CASE WHEN level = 'ontario' THEN regexp_replace(replace(payee, ' Of ', ' of '), '[. ]+$', '') END AS party,
    sum(amount) AS amount
FROM core.payments
WHERE organization ILIKE '%chief electoral officer%' AND (
    source = 'public_accounts.transfer_payments'
    OR source = 'ontario.payments' AND regexp_matches(payee, '\b(Party|Parti)\b', 'i')
)
GROUP BY ALL ORDER BY level, year_start, kind, party;
