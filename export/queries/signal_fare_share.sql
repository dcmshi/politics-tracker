-- Transit whose fares cover less than $fare_share of what it costs to run. Counted as in
-- transport_transit_costs.sql. metric is the part fares do not cover.
WITH y AS (
    SELECT year, trips,
        expenses + coalesce(accessible_expenses, 0) - coalesce(amortization, 0) - coalesce(accessible_amortization, 0)
            - coalesce(interest, 0) AS cost,
        fares_and_fees + coalesce(accessible_fares_and_fees, 0) AS fares
    FROM raw.ontario_municipal_transit WHERE municipality_id = $municipality_id
)
SELECT $level AS level, coalesce((SELECT max(organization_key) FROM organization_of WHERE level = $level AND published_name = $organization), $organization) AS organization_id,
    NULL AS program, make_date(year, 1, 1) AS year_start, NULL AS award_year_start,
    1 - fares / cost AS metric, cost - fares AS amount, cost AS base_amount,
    NULL AS count, NULL AS base_count, NULL AS case_name, NULL AS case_detail
FROM y WHERE cost > 0 AND fares / cost < $fare_share
ORDER BY year_start;
