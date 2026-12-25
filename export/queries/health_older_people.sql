-- People in Ontario aged 65 or more, and 80 or more, on July 1 of each year.
SELECT period_date AS day, max(value) FILTER (series = 'population_65_plus') AS over_65,
    max(value) FILTER (series = 'population_80_plus') AS over_80
FROM core.reference_series
WHERE geography = 'Ontario' AND series IN ('population_65_plus', 'population_80_plus')
GROUP BY ALL ORDER BY day;
