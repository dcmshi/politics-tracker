-- Programs that spent far more ($sign 1) or far less (-1) than planned, every complete year of
-- one source. A program with no actual figure at all may have been renamed, and is left out.
-- Lines that are not programs are listed in ingest/seeds/signal_exclusions.csv.
SELECT a.level, n.organization_key AS organization_id, a.program, a.year_start, NULL AS award_year_start,
    $sign * (sum(a.actual) / sum(a.budget) - 1) AS metric, $sign * (sum(a.actual) - sum(a.budget)) AS amount, sum(a.budget) AS base_amount,
    NULL AS count, NULL AS base_count, NULL AS case_name, NULL AS case_detail
FROM annual_spending a JOIN organization_of n ON n.level = a.level AND n.published_name = a.organization
WHERE a.source = $source AND a.is_complete AND a.program IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM core.signal_exclusions e
                  WHERE e.level = a.level AND coalesce(e.organization, a.organization) = a.organization
                    AND coalesce(e.program, a.program) = a.program)
GROUP BY ALL
HAVING sum(a.budget) >= $min_budget AND sum(a.actual) >= 0 AND metric >= $threshold
ORDER BY ALL;
