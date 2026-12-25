-- Transit whose cost left after fares, for each trip and after inflation, is far above what it was
-- $trip_cost_years years earlier. Counted as in transport_transit_costs.sql: depreciation and interest are
-- left out. amount is the year's cost not covered by fares, base_amount all of the cost.
WITH y AS (
    SELECT year, trips,
        expenses + coalesce(accessible_expenses, 0) - coalesce(amortization, 0) - coalesce(accessible_amortization, 0)
            - coalesce(interest, 0) AS cost,
        fares_and_fees + coalesce(accessible_fares_and_fees, 0) AS fares
    FROM raw.ontario_municipal_transit WHERE municipality_id = $municipality_id AND trips > 0
), prices AS (
    SELECT year(period_date) AS year, avg(value) AS cpi FROM core.reference_series
    WHERE series = 'cpi' AND geography = $price_place GROUP BY ALL
), each_trip AS (
    SELECT y.year, trips, cost, cost - fares AS net_cost, (cost - fares) / trips / cpi AS real_net_cost
    FROM y JOIN prices USING (year)
)
SELECT $level AS level, coalesce((SELECT max(organization_key) FROM organization_of WHERE level = $level AND published_name = $organization), $organization) AS organization_id,
    NULL AS program, make_date(now.year, 1, 1) AS year_start, NULL AS award_year_start,
    now.real_net_cost / before.real_net_cost - 1 AS metric, now.net_cost AS amount, now.cost AS base_amount,
    NULL AS count, NULL AS base_count, NULL AS case_name, NULL AS case_detail
FROM each_trip now JOIN each_trip before ON before.year = now.year - $trip_cost_years
WHERE before.real_net_cost > 0 AND now.real_net_cost / before.real_net_cost - 1 >= $trip_cost_rise
ORDER BY year_start;
