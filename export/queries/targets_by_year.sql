-- Federal results targets by outcome, one row per results report.
SELECT fy_ef AS fiscal_year,
    count(*) FILTER (target_status = 'met') AS met,
    count(*) FILTER (target_status = 'not met') AS not_met,
    count(*) FILTER (target_status = 'to be achieved') AS to_be_achieved,
    count(*) FILTER (target_status IS NULL OR target_status NOT IN ('met', 'not met', 'to be achieved')) AS not_available
FROM raw.infobase_results WHERE doc = 'Departmental Results Report'
GROUP BY ALL ORDER BY fiscal_year;
