-- The same question for purchasing cards, which are published as monthly totals: by value.
SELECT e.level, n.organization_key AS organization_id, NULL AS program, date_trunc('year', period_start)::DATE AS year_start,
    NULL AS award_year_start, sum(amount) FILTER (month(period_start) = $last_month) / sum(amount) AS metric,
    sum(amount) FILTER (month(period_start) = $last_month) AS amount, sum(amount) AS base_amount,
    NULL AS count, NULL AS base_count, NULL AS case_name, NULL AS case_detail
FROM core.expenses e JOIN organization_of n ON n.level = e.level AND n.published_name = e.organization
WHERE e.source = $source AND e.level = $level AND year(period_start) BETWEEN year($first) AND year($last)
GROUP BY ALL HAVING sum(amount) >= $min_card_value AND metric >= $year_end
ORDER BY ALL;
