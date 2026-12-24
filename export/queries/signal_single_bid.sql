-- Federal organizations whose competitions often drew one bid, over the newest complete
-- years; one row per year. Zero and blank are not credible for a competition and are left out.
WITH scope AS (
    SELECT c.level, n.organization_id, c.year_start, c.value, c.number_of_bids = 1 AS single
    FROM contracts c JOIN core.organization_names n ON n.level = c.level AND n.published_name = c.organization
    WHERE n.organization_id IS NOT NULL AND c.level = $level AND c.year_start BETWEEN $first AND $last
      AND c.procurement_method = 'competitive' AND c.number_of_bids >= 1
), tested AS (
    SELECT level, organization_id, sum(value) FILTER (single) / nullif(sum(value), 0) AS overall
    FROM scope GROUP BY ALL HAVING sum(value) >= $min_contract_value AND count(*) >= $min_contracts AND overall >= $sole_source
)
SELECT level, organization_id, NULL AS program, year_start, NULL AS award_year_start,
    coalesce(sum(value) FILTER (single) / nullif(sum(value), 0), 0) AS metric, any_value(overall) AS overall_metric,
    coalesce(sum(value) FILTER (single), 0) AS amount, sum(value) AS base_amount,
    count(*) FILTER (single) AS count, count(*) AS base_count, NULL AS case_name, NULL AS case_detail
FROM scope JOIN tested USING (level, organization_id) GROUP BY ALL ORDER BY ALL;
