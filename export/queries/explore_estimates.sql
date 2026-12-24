-- What ministries asked the legislature for beside what they spent, whole ministries (program NULL)
-- and programs. The Estimates publish no spending. The audited ministry accounts count the same
-- things: a ministry's restated spending in a later Estimates page is its figure in the accounts.
WITH amounts AS (
    SELECT s.period_start AS year_start, n.organization_id, s.program, s.source = $source AS is_plan, s.amount
    FROM core.spending s JOIN core.organization_names n ON n.level = s.level AND n.published_name = s.organization
    WHERE n.organization_id IS NOT NULL
      AND ((s.source = $source AND s.measure = 'budget') OR (s.source = 'ontario.ministry_statements' AND s.measure = 'actual'))
), both_levels AS (
    SELECT * REPLACE (NULL AS program) FROM amounts
    UNION ALL SELECT * FROM amounts WHERE program IS NOT NULL
)
SELECT year_start, organization_id, max(program) AS program, 'budget' AS plan_measure,
    sum(amount) FILTER (is_plan) AS plan, sum(amount) FILTER (NOT is_plan) AS actual
FROM both_levels GROUP BY year_start, organization_id, lower(program)
HAVING plan IS NOT NULL AND actual IS NOT NULL
ORDER BY year_start, organization_id, program;
