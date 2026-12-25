-- Transit in the City's yearly accounts, by year: with depreciation, and without it.
SELECT make_date(year(period_start), 1, 1) AS year_start, sum(amount) AS with_depreciation,
    sum(amount) FILTER (coalesce(category, '') NOT IN (SELECT unnest($leaves_out))) AS without_depreciation
FROM core.spending
WHERE source = 'legislatures.fir_toronto' AND measure = 'actual' AND organization ILIKE 'transit - %'
GROUP BY ALL ORDER BY year_start;
