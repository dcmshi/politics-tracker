-- Transit whose cost beyond fares of each trip is in the highest part of Ontario's larger services in the year.
-- metric is how far it is above the middle service, and amount what that comes to for all its trips.
SELECT $level AS level, coalesce((SELECT max(organization_key) FROM organization_of WHERE level = $level AND published_name = $organization), $organization) AS organization_id,
    NULL AS program, make_date(year, 1, 1) AS year_start, NULL AS award_year_start,
    net_cost_per_trip / middle_net_cost - 1 AS metric, (net_cost_per_trip - middle_net_cost) * trips AS amount,
    operating_cost AS base_amount, NULL AS count, NULL AS base_count, NULL AS case_name, NULL AS case_detail
FROM transit_tests
WHERE municipality_id = $municipality_id AND middle_net_cost > 0 AND net_cost_per_trip > high_net_cost
ORDER BY year_start;
