-- Federal contracts that grew far past their value at award: one row per contract and fiscal
-- year in which a report changed its value. year_start is when it changed, award_year_start
-- when it was signed. The changes of one contract add up to its whole growth.
WITH grown AS (
    SELECT c.contract_id, n.organization_key AS organization_id, coalesce(c.vendor_name, name_label(c.vendor_name_kind)) AS vendor_name, c.description, c.year_start AS award_year_start,
        c.original_value, c.value / c.original_value - 1 AS growth
    FROM contracts c JOIN organization_of n ON n.level = c.level AND n.published_name = c.organization
    WHERE c.level = 'federal' AND c.year_start >= $from
      AND c.original_value >= $min_original AND c.value - c.original_value >= $min_growth_dollars
      AND c.value / c.original_value - 1 >= $growth
), yearly AS (  -- value after the last report of each fiscal year
    SELECT g.*, make_date((r.quarter_key // 10)::INTEGER, 4, 1) AS year_start,
        arg_max(r.contract_value, (r.is_latest, r.quarter_key, coalesce(r.instrument_type, '') = 'A', r.reference_number)) AS value
    FROM grown g JOIN raw.federal_contracts r USING (contract_id)
    WHERE r.contract_value IS NOT NULL GROUP BY ALL
), changes AS (
    SELECT *, value::DECIMAL(18, 2) - coalesce(lag(value) OVER (PARTITION BY contract_id ORDER BY year_start), original_value)::DECIMAL(18, 2) AS change
    FROM yearly
)
SELECT 'federal' AS level, organization_id, NULL AS program, year_start, award_year_start, growth AS metric,
    change AS amount, original_value AS base_amount, NULL AS count, NULL AS base_count,
    vendor_name AS case_name,
    description AS case_detail, contract_id AS case_id
FROM changes WHERE change <> 0 ORDER BY ALL;
