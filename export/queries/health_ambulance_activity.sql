-- Emergency calls and transports of Toronto's ambulances by year, and the time, in seconds, within which 9 of 10
-- life-threatening calls were reached.
SELECT year_start, max(value) FILTER (item = 'Emergency calls') AS calls,
    max(value) FILTER (item = 'Emergency transports') AS transports, max(value) FILTER (item = 'wait') AS wait_seconds
FROM (
    SELECT period_start AS year_start, item, value FROM core.counts WHERE source = 'health.toronto_ambulances'
    UNION ALL SELECT date_trunc('year', period_date)::DATE, 'wait', value FROM core.reference_series
    WHERE source = 'health.toronto_ambulances'
) GROUP BY year_start ORDER BY year_start;
