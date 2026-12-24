-- Organizations that signed many of a year's contracts in the last month of the fiscal year;
-- one row per complete year. The share is by NUMBER, so that one very large contract does
-- not raise the signal.
SELECT c.level, n.organization_key AS organization_id, NULL AS program, c.year_start, NULL AS award_year_start,
    count(*) FILTER (month(contract_date) = $last_month) / count(*) AS metric,
    coalesce(sum(value) FILTER (month(contract_date) = $last_month), 0) AS amount, sum(value) AS base_amount,
    count(*) FILTER (month(contract_date) = $last_month) AS count, count(*) AS base_count, NULL AS case_name, NULL AS case_detail
FROM contracts c JOIN organization_of n ON n.level = c.level AND n.published_name = c.organization
WHERE c.level = $level AND c.year_start BETWEEN $first AND $last
GROUP BY ALL HAVING count(*) >= $min_records AND metric >= $year_end
ORDER BY ALL;
