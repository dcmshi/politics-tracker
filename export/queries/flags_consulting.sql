-- Federal: share of an organization's contract value spent on management and information
-- technology consultants (economic object codes 0491 and 0473, as coded by the department).
SELECT c.organization, sum(c.value) AS total_value, count(*) AS contracts,
    sum(c.value) FILTER (ltrim(r.economic_object_code, '0') IN ('491', '473')) AS consulting
FROM contracts c JOIN raw.federal_contracts r ON r.contract_id = c.contract_id AND r.is_latest
WHERE c.level = 'federal' AND c.year_start BETWEEN $first AND $last AND c.organization IS NOT NULL
GROUP BY c.organization ORDER BY c.organization;
