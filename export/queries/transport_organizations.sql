-- One government's transportation spending by organization and year, in one source and measure.
SELECT make_date(year(period_start), month(period_start), 1) AS year_start, organization, sum(amount) AS amount
FROM core.spending
WHERE source = $source AND measure = $measure AND grain = 'year' AND sector = 'Transportation and infrastructure'
GROUP BY ALL ORDER BY year_start, amount DESC, organization;
