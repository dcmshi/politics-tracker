-- The same test for Toronto police commands, whose approved budget and actual spending are
-- published in a table of their own.
SELECT 'toronto' AS level, n.organization_id, p.command AS program, make_date(p.year::INTEGER, 1, 1) AS year_start,
    NULL AS award_year_start, $sign * (actual / budget - 1) AS metric, $sign * (actual - budget) AS amount, budget AS base_amount,
    NULL AS count, NULL AS base_count, NULL AS case_name, NULL AS case_detail
FROM (SELECT year, command, sum(amount::DECIMAL(18, 2)) FILTER (budget_type = 'Approved Budget') AS budget,
          sum(amount::DECIMAL(18, 2)) FILTER (budget_type = 'Actual Expenditures') AS actual
      FROM raw.toronto_police_by_command WHERE category NOT IN ('Revenues', 'Not_Used') GROUP BY ALL) p
CROSS JOIN (SELECT DISTINCT n.organization_key AS organization_id FROM core.spending s
            JOIN organization_of n ON n.level = s.level AND n.published_name = s.organization
            WHERE s.source = $source) n
WHERE budget >= $min_budget AND actual >= 0 AND metric >= $threshold
ORDER BY ALL;
