-- Bank of Canada interest rates, averaged over each fiscal year with all twelve months. In percent.
SELECT series, make_date(year(period_date - INTERVAL 3 MONTH), 4, 1) AS year_start, avg(value) AS rate
FROM core.reference_series WHERE source = 'apis.interest_rates' AND value IS NOT NULL
GROUP BY ALL HAVING count(*) = 12 ORDER BY series, year_start;
