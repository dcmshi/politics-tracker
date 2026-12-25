-- TEMP TABLE office_purchases: every line of MPs' and senators' published expense reports, dated by quarter.
-- * name and name_key are written as in commons_expenses_by_member.sql.
-- * kind_of_purchase: what it was for, from PURCHASES in export/config.py. Purposes are published in
--   hundreds of wordings, which change over the years.
-- * Senators' contract lines are left out: they give the value of a contract, not what was paid.
CREATE OR REPLACE TEMP TABLE office_purchases AS
WITH published AS (
    SELECT 'mp' AS role, trim(regexp_replace(person_name, '^([^,]+)[,.] *((Right )?Hon\. *)?(.*)$', '\4 \1')) AS name,
        -- "2026-1" is April to June 2025.
        make_date(left(quarter, 4)::INTEGER - 1, 4, 1) + INTERVAL ((right(quarter, 1)::INTEGER - 1) * 3) MONTH AS period_start,
        kind, description AS purpose, supplier, start_date AS day, amount::DECIMAL(18, 2) AS amount
    FROM {commons}
    UNION ALL
    SELECT 'senator', person_name, make_date(left(quarter, 4)::INTEGER, right(quarter, 1)::INTEGER * 3 - 2, 1),
        kind, purpose, provider, try_cast(start_date AS DATE), amount::DECIMAL(18, 2)
    FROM {senate} WHERE kind <> 'contract' AND person_group IN ('Senators', 'SenatorsOther', 'HouseOfficers')
)
SELECT role, name, lower(strip_accents(name)) AS name_key, period_start::DATE AS period_start,
    year(period_start - INTERVAL 3 MONTH) AS start_year, kind, purpose, supplier,
    -- A few dates are typing errors at the source.
    CASE WHEN day BETWEEN period_start - INTERVAL 2 YEAR AND period_start + INTERVAL 1 YEAR THEN day END AS day,
    amount, {purchase} AS kind_of_purchase
FROM published WHERE amount IS NOT NULL;
