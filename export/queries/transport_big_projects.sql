-- Transit projects on Ontario's list with a published cost, costliest first, and how many in $municipality
-- have none. The list gives one cost, as it stands now: never the first estimate.
SELECT title, municipality, status, end_date, total_cost,
    count(*) FILTER (municipality = $municipality) OVER () AS listed_there,
    count(*) FILTER (municipality = $municipality AND total_cost IS NULL) OVER () AS without_cost_there,
    count(*) FILTER (municipality = $municipality AND total_cost IS NULL AND status = 'Under construction') OVER () AS building_without_cost
FROM core.infrastructure_projects
WHERE source = 'ontario.ontario_builds' AND category = 'Transit'
ORDER BY total_cost DESC NULLS LAST, title;
