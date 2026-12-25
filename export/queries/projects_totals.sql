-- What each government's list holds. The lists overlap, so these are never added together.
SELECT level, count(*) AS projects, count(total_cost) AS with_cost, sum(total_cost) AS total_cost,
    sum(government_contribution) AS government_contribution, count(*) FILTER (located) AS located,
    count(*) FILTER (status = 'Complete') AS complete,
    count(*) FILTER (status = 'Under construction') AS under_construction,
    count(*) FILTER (status = 'Planning') AS planning,
    count(*) FILTER (status IS NULL OR status NOT IN ('Complete', 'Under construction', 'Planning')) AS other_status,
    count(*) FILTER (named_elsewhere) AS named_elsewhere
FROM projects GROUP BY level ORDER BY level;
