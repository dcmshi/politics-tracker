-- The largest contracts signed in each year, per organization, with the year's totals.
-- A contract's whole current value counts in the year it was signed.
WITH ranked AS (
    SELECT c.*, n.organization_id, row_number() OVER (PARTITION BY n.organization_id, year_start
            ORDER BY value DESC NULLS LAST, contract_id, vendor_name) AS place,
        count(*) OVER (PARTITION BY n.organization_id, year_start) AS total_count,
        sum(value) OVER (PARTITION BY n.organization_id, year_start) AS total_amount
    FROM contracts c JOIN core.organization_names n ON n.level = c.level AND n.published_name = c.organization
    WHERE c.level = $level AND n.organization_id IS NOT NULL AND year_start IS NOT NULL
)
SELECT organization_id, year_start, total_count, total_amount, contract_date AS date, vendor_name AS name, vendor_name_kind AS name_name_kind,
    description, value AS amount, original_value AS original_amount, end_date, procurement_method AS detail, contract_id AS reference
FROM ranked WHERE place <= $shown ORDER BY organization_id, year_start, place;
