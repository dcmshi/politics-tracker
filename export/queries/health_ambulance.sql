-- One area's ambulances ($area): the share of calls reached within the time the area set itself,
-- by how serious the call was, and that target. SCA is sudden cardiac arrest; CTAS 1 is the most
-- urgent of five levels, CTAS 5 the least.
SELECT make_date(year, 1, 1) AS year_start, severity, target_minutes, planned_share, actual_share
FROM raw.ontario_ambulance_response WHERE area = $area AND actual_share IS NOT NULL
ORDER BY year_start, severity;
