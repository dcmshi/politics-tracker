-- Organizations that left a large part of the money approved by year end unspent. A year of negative
-- spending is left out, as in signal_plan_gap.sql: revenue was above costs, which is not money unspent.
SELECT a.level, n.organization_key AS organization_id, NULL AS program, a.year_start, NULL AS award_year_start,
    1 - sum(a.actual) / sum(a.budget) AS metric, sum(a.budget) - sum(a.actual) AS amount, sum(a.budget) AS base_amount,
    NULL AS count, NULL AS base_count, NULL AS case_name, NULL AS case_detail
FROM annual_spending a JOIN organization_of n ON n.level = a.level AND n.published_name = a.organization
WHERE a.source = $source AND a.is_complete AND a.budget_measure = 'authority'
  AND NOT EXISTS (SELECT 1 FROM core.signal_exclusions e
                  WHERE e.level = a.level AND e.organization = a.organization AND e.program IS NULL)
GROUP BY ALL
HAVING sum(a.budget) >= $min_authority AND sum(a.actual) >= 0 AND 1 - sum(a.actual) / sum(a.budget) >= $lapsed_department
ORDER BY ALL;
