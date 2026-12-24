-- Federal results targets, per organization, in the newest results reports. Only indicators
-- with an outcome are counted: "to be achieved" and "not available" are left out.
SELECT fy_ef AS fiscal_year, organization,
    count(*) FILTER (target_status = 'not met') AS missed,
    count(*) FILTER (target_status IN ('met', 'not met')) AS assessed
FROM raw.infobase_results
WHERE doc = 'Departmental Results Report'
  AND fy_ef = (SELECT max(fy_ef) FROM raw.infobase_results WHERE doc = 'Departmental Results Report')
GROUP BY ALL ORDER BY organization;
