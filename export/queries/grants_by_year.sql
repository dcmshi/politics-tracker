-- Grant agreements by the year they start, up to the day the data was loaded. The whole multi-year value counts in that year.
SELECT level, CASE WHEN level = 'toronto' THEN date_trunc('year', agreement_date)::DATE
        ELSE make_date(year(agreement_date - INTERVAL 3 MONTH), 4, 1) END AS year_start,
    count(*) AS grants, sum(value) AS value
FROM core.grants WHERE agreement_date IS NOT NULL AND agreement_date <= $last_day
GROUP BY ALL ORDER BY level, year_start;
