-- The names each organization was published under in one source, with the years of each.
SELECT organization_id, organization AS name, min(year_start) AS first_year, max(year_start) AS last_year
FROM explore_spending WHERE source = $source AND measure = $measure
GROUP BY ALL ORDER BY organization_id, first_year, name;
