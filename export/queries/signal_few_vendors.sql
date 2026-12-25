-- Organizations whose three largest vendors hold most of their contract value over the
-- newest complete years; one row per vendor and year. The metric is the three together. Contracts that
-- name no vendor are left out of the test: nobody can say whose they are.
WITH scope AS (
    SELECT c.level, n.organization_key AS organization_id, c.year_start, c.value, c.vendor_key, c.vendor_name
    FROM contracts c JOIN organization_of n ON n.level = c.level AND n.published_name = c.organization
    WHERE c.level = $level AND c.year_start BETWEEN $first AND $last AND c.vendor_key <> ''
), tested AS (
    SELECT organization_id FROM scope GROUP BY ALL
    HAVING sum(value) >= $min_contract_value AND count(*) >= $min_contracts
), vendors AS (
    SELECT organization_id, vendor_key, mode(vendor_name ORDER BY vendor_name) AS vendor, sum(value) AS vendor_value,
        row_number() OVER (PARTITION BY organization_id ORDER BY sum(value) DESC, vendor_key) AS place,
        count(*) OVER (PARTITION BY organization_id) AS vendor_count,
        sum(sum(value)) OVER (PARTITION BY organization_id) AS total
    FROM scope JOIN tested USING (organization_id) WHERE value > 0 GROUP BY organization_id, vendor_key
), top AS (
    SELECT *, sum(vendor_value) OVER (PARTITION BY organization_id) / total AS overall
    FROM vendors WHERE place <= 3
), yearly AS (
    SELECT organization_id, year_start, sum(value) AS year_value FROM scope WHERE value > 0 GROUP BY ALL
), parts AS (
    SELECT level, organization_id, year_start, vendor_key, sum(value) AS amount FROM scope WHERE value > 0 GROUP BY ALL
)
SELECT p.level, organization_id, NULL AS program, year_start, NULL AS award_year_start,
    sum(p.amount) OVER (PARTITION BY organization_id, year_start) / y.year_value AS metric, t.overall AS overall_metric,
    p.amount, y.year_value AS base_amount, NULL AS count, NULL AS base_count,
    t.vendor AS case_name, 'One of ' || t.vendor_count || ' vendors' AS case_detail, vendor_key AS case_id
FROM parts p JOIN top t USING (organization_id, vendor_key) JOIN yearly y USING (organization_id, year_start)
WHERE t.overall >= $top3 ORDER BY ALL;
