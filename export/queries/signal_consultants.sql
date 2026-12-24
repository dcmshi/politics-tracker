-- Federal organizations whose contract value goes largely to management and information
-- technology consultants (economic object codes 0491 and 0473, as coded by the department),
-- over the newest complete years; one row per year.
WITH scope AS (
    SELECT c.level, n.organization_key AS organization_id, c.year_start, c.value,
        ltrim(r.economic_object_code, '0') IN ('491', '473') AS consulting
    FROM contracts c JOIN organization_of n ON n.level = c.level AND n.published_name = c.organization
    JOIN raw.federal_contracts r ON r.contract_id = c.contract_id AND r.is_latest
    WHERE c.level = $level AND c.year_start BETWEEN $first AND $last
), tested AS (
    SELECT organization_id, sum(value) FILTER (consulting) / nullif(sum(value), 0) AS overall
    FROM scope GROUP BY ALL HAVING sum(value) >= $min_contract_value AND overall >= $consulting
)
SELECT level, organization_id, NULL AS program, year_start, NULL AS award_year_start,
    coalesce(sum(value) FILTER (consulting) / nullif(sum(value), 0), 0) AS metric, any_value(overall) AS overall_metric,
    coalesce(sum(value) FILTER (consulting), 0) AS amount, sum(value) AS base_amount,
    count(*) FILTER (consulting) AS count, count(*) AS base_count, NULL AS case_name, NULL AS case_detail
FROM scope JOIN tested USING (organization_id) GROUP BY ALL ORDER BY ALL;
