-- Current base pay of a senator.
SELECT annual_amount, effective_date FROM raw.politician_pay_history
WHERE role = 'Senator' AND kind = 'base' AND annual_amount IS NOT NULL ORDER BY effective_date DESC LIMIT 1;
