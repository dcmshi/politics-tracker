-- The largest payments to named payees in each year, per organization: Ontario's Public
-- Accounts, or the City's consultants. Lines that total unnamed payees are left out.
WITH payees AS (
    SELECT n.organization_id, p.period_start AS year_start, p.payee, p.payment_type, sum(p.amount) AS amount
    FROM named_payments p JOIN core.organization_names n ON n.level = p.level AND n.published_name = p.organization
    WHERE p.level = $level AND n.organization_id IS NOT NULL AND payee IS NOT NULL AND payee NOT ILIKE 'accounts under%'
    GROUP BY ALL
), ranked AS (
    SELECT *, row_number() OVER (PARTITION BY organization_id, year_start ORDER BY amount DESC NULLS LAST, payee, payment_type) AS place,
        count(*) OVER (PARTITION BY organization_id, year_start) AS total_count,
        sum(amount) OVER (PARTITION BY organization_id, year_start) AS total_amount
    FROM payees
)
SELECT organization_id, year_start, total_count, total_amount, NULL AS date, payee AS name, NULL AS name_name_kind, NULL AS description, amount,
    NULL AS original_amount, NULL AS end_date, payment_type AS detail, NULL AS reference
FROM ranked WHERE place <= $shown ORDER BY organization_id, year_start, place;
