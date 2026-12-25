-- The City of Toronto's own figures in the columns of health_ambulance.sql. A year not handed in yet has no share.
SELECT make_date(year, 1, 1) AS year_start, severity, target_minutes, planned_share, actual_share
FROM raw.toronto_ambulance_response WHERE stage = 'arrival' AND actual_share IS NOT NULL
ORDER BY year_start, severity;
