-- Planned or approved money beside actual spending, both from the same source, for complete
-- years only. plan_measure: authority (approved by year end), budget (original plan) or planned.
SELECT a.year_start, n.organization_id, a.program, any_value(a.budget_measure) AS plan_measure,
    sum(a.budget) AS plan, sum(a.actual) AS actual
FROM annual_spending a JOIN core.organization_names n ON n.level = a.level AND n.published_name = a.organization
WHERE a.source = $source AND a.is_complete AND n.organization_id IS NOT NULL
GROUP BY ALL HAVING sum(a.budget) IS NOT NULL AND sum(a.actual) IS NOT NULL
ORDER BY a.year_start, n.organization_id, a.program;
