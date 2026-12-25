-- Whole governments' spending in their audited accounts (BASES, "audited_accounts"), by year, with
-- interest apart as in basis_amounts.sql. Finance Canada publishes the total and the interest.
WITH found AS (
    SELECT basis, level, period_start AS year_start,
        sum(amount) FILTER (item IN ('Total expenses', 'Total expenditures')) AS total,
        sum(amount) FILTER (item IN ('Public debt charges', 'Debt charges')) AS interest
    FROM core.finances
    WHERE source = 'government_finances.reference_tables' AND statement IN ('Expenses', 'Ontario')
    GROUP BY ALL HAVING total IS NOT NULL AND interest IS NOT NULL
)
SELECT basis, level, year_start, 'Debt charges' AS sector, interest AS amount FROM found
UNION ALL
SELECT basis, level, year_start, NULL, total - interest FROM found
ORDER BY basis, level, year_start, sector;
