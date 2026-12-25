-- One government's transportation spending by organization and year, in one source and measure, without
-- the categories the way of counting leaves out ($leaves_out).
SELECT make_date(year(period_start), month(period_start), 1) AS year_start, organization, sum(amount) AS amount
FROM core.spending
WHERE source = $source AND measure = $measure AND grain = 'year' AND sector = 'Transportation and infrastructure'
    AND coalesce(category, '') NOT IN (SELECT unnest($leaves_out))
GROUP BY ALL ORDER BY year_start, amount DESC, organization;
