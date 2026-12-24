-- Ontario Builds projects well past their published target date, on the day the list was
-- published, and not marked complete. The year is the one the target date fell in.
WITH p AS (
    SELECT *, try_strptime(regexp_extract(source_file, '(20\d{6})', 1), '%Y%m%d')::DATE AS published
    FROM core.infrastructure_projects WHERE source = $source
)
SELECT p.level, n.organization_id, NULL AS program, make_date(year(end_date - INTERVAL 3 MONTH), 4, 1) AS year_start,
    NULL AS award_year_start, datediff('month', end_date, published) AS metric, coalesce(total_cost, 0) AS amount, NULL AS base_amount,
    1 AS count, NULL AS base_count, coalesce(title, 'Untitled project') || coalesce(' (' || municipality || ')', '') AS case_name,
    'Target date ' || end_date || '; ' || lower(coalesce(status, 'not complete')) AS case_detail, project_id AS case_id
FROM p JOIN core.organization_names n ON n.level = p.level AND n.published_name = p.organization
WHERE coalesce(status, '') <> 'Complete' AND end_date <= published - to_months($months_late) AND n.organization_id IS NOT NULL
ORDER BY ALL;
