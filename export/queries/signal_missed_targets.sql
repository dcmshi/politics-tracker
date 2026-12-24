-- Federal departments that missed at least half their published results targets in a year;
-- one row per program or core responsibility with a miss. Only targets with an outcome count.
WITH assessed AS (
    SELECT o.organization_id, r.fy_ef, r.activity_name, count(*) FILTER (r.target_status = 'not met') AS missed, count(*) AS n
    FROM raw.infobase_results r JOIN core.organizations o ON o.level = 'federal' AND o.organization_id = r.org_id::VARCHAR
    WHERE r.doc = 'Departmental Results Report' AND r.target_status IN ('met', 'not met') GROUP BY ALL
), totals AS (
    SELECT organization_id, fy_ef, sum(missed)::BIGINT AS missed, sum(n)::BIGINT AS n FROM assessed GROUP BY ALL
    HAVING sum(n) >= $min_targets AND sum(missed) / sum(n) >= $missed_targets
)
SELECT 'federal' AS level, organization_id, NULL AS program, make_date(left(fy_ef, 4)::INTEGER, 4, 1) AS year_start,
    NULL AS award_year_start, t.missed / t.n AS metric, NULL AS amount, NULL AS base_amount,
    t.missed AS count, t.n AS base_count, a.activity_name AS case_name,
    a.missed || ' of ' || a.n || ' targets not met' AS case_detail
FROM totals t JOIN assessed a USING (organization_id, fy_ef) WHERE a.missed > 0 ORDER BY ALL;
