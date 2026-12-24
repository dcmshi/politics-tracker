-- Ontario Builds projects a year or more past their published target date, on the day the
-- list was published, and not marked complete.
WITH p AS (
    SELECT *, try_strptime(regexp_extract(source_file, '(20\d{6})', 1), '%Y%m%d')::DATE AS published
    FROM core.infrastructure_projects WHERE source = 'ontario.ontario_builds'
)
SELECT title, organization, municipality, end_date, total_cost, published, status,
    datediff('month', end_date, published) AS months_late
FROM p WHERE coalesce(status, '') <> 'Complete' AND end_date <= published - to_months($months)
ORDER BY total_cost DESC NULLS LAST, title, municipality, organization, end_date, status;
