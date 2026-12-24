-- Full-time equivalents per organization and year, from one source.
SELECT s.period_start AS year_start, n.organization_id, s.measure, sum(s.fte) AS fte
FROM core.staffing s JOIN core.organization_names n ON n.level = s.level AND n.published_name = s.organization
WHERE s.source = $source AND n.organization_id IS NOT NULL
GROUP BY ALL ORDER BY n.organization_id, year_start, s.measure;
