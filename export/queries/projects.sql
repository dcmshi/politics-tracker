-- Infrastructure projects. Projects from different governments can be the same building site.
SELECT level, project_id, coalesce(title, 'Untitled project') AS title, category, municipality,
    CASE WHEN latitude BETWEEN 41 AND 84 AND longitude BETWEEN -142 AND -52 THEN latitude END AS latitude,
    CASE WHEN latitude BETWEEN 41 AND 84 AND longitude BETWEEN -142 AND -52 THEN longitude END AS longitude,
    status, start_date, end_date, total_cost, government_contribution, count(*) OVER () AS total_rows
FROM core.infrastructure_projects
ORDER BY total_cost DESC NULLS LAST, title, municipality, project_id,
    category, status, end_date, latitude, longitude, start_date LIMIT 5000;
