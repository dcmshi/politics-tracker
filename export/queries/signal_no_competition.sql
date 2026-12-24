-- Organizations that awarded much of their contract value without competition over the
-- newest complete years; one row per year. Contracts with no stated method are left out. A contract
-- given after an advance notice is not in the share; other_* is the figure with them.
WITH scope AS (
    SELECT c.level, n.organization_key AS organization_id, c.year_start, c.value,
        c.procurement_method = 'non_competitive' AS sole, c.procurement_method IN ('non_competitive', 'advance_notice') AS sole_or_notice
    FROM contracts c JOIN organization_of n ON n.level = c.level AND n.published_name = c.organization
    WHERE c.level = $level AND c.year_start BETWEEN $first AND $last
      AND c.procurement_method <> 'unknown'
), tested AS (
    SELECT level, organization_id, sum(value) FILTER (sole) / nullif(sum(value), 0) AS overall,
        sum(value) FILTER (sole_or_notice) / nullif(sum(value), 0) AS other_overall, sum(value) FILTER (sole_or_notice) AS other_amount
    FROM scope GROUP BY ALL HAVING sum(value) >= $min_contract_value AND count(*) >= $min_contracts AND overall >= $sole_source
)
SELECT level, organization_id, NULL AS program, year_start, NULL AS award_year_start,
    coalesce(sum(value) FILTER (sole) / nullif(sum(value), 0), 0) AS metric, any_value(overall) AS overall_metric,
    any_value(other_overall) AS other_metric, any_value(other_amount) AS other_amount,
    coalesce(sum(value) FILTER (sole), 0) AS amount, sum(value) AS base_amount,
    count(*) FILTER (sole) AS count, count(*) AS base_count, NULL AS case_name, NULL AS case_detail
FROM scope JOIN tested USING (level, organization_id) GROUP BY ALL ORDER BY ALL;
