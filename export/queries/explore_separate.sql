-- A second set of yearly accounts that counts differently and has its own list of services.
SELECT period_start AS year_start, organization AS name, any_value(program ORDER BY program) AS group_name,
    arg_max(coalesce(sector, 'Other'), (amount, sector)) AS sector, sum(amount) AS amount
FROM core.spending
WHERE source = $source AND measure = $measure AND grain = 'year' AND organization IS NOT NULL
  AND NOT list_contains($leaves_out::VARCHAR[], coalesce(category, ''))
GROUP BY ALL ORDER BY year_start, name;
