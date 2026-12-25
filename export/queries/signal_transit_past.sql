-- Transit whose fares paid less of its running cost than in its own average before the pandemic, by more than
-- $fare_share_fall. amount is what the lower share comes to in the year; base_amount is all of the cost.
SELECT $level AS level, coalesce((SELECT max(organization_key) FROM organization_of WHERE level = $level AND published_name = $organization), $organization) AS organization_id,
    NULL AS program, make_date(year, 1, 1) AS year_start, NULL AS award_year_start,
    base_share - share_from_fares AS metric, (base_share - share_from_fares) * operating_cost AS amount, operating_cost AS base_amount,
    NULL AS count, NULL AS base_count, NULL AS case_name, NULL AS case_detail
FROM transit_tests
WHERE municipality_id = $municipality_id AND year > $base_last AND base_share - share_from_fares > $fare_share_fall
ORDER BY year_start;
