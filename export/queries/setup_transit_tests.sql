-- TEMP TABLE transit_tests: each year of each Ontario transit service with {min_trips} trips or more in it, held against
-- its own past and against the others. Counted as in transport_transit_costs.sql: costs leave out depreciation and
-- interest, and service for people with disabilities is added. Returns whose fares are above their whole cost cannot
-- be right and are left out (transport_compared.sql names them).
-- * base_share: the average share of the cost that fares paid in {base_first} to {base_last}, the last years before the
--   pandemic; NULL with fewer than three of them.
-- * middle_net_cost, high_net_cost: the median cost beyond fares of a trip among the services of the year, and where
--   the highest part starts (the quantile {quantile}). No size bands: larger services were somewhat cheaper before
--   2020 (rank correlation of trips and cost -0.4 to -0.5), but hardly since 2022 (-0.2 to 0), and a band of the
--   largest would hold seven services.
CREATE OR REPLACE TEMP TABLE transit_tests AS
WITH y AS (
    SELECT year, municipality_id, municipality, trips,
        expenses + coalesce(accessible_expenses, 0) - coalesce(amortization, 0) - coalesce(accessible_amortization, 0)
            - coalesce(interest, 0) AS operating_cost,
        fares_and_fees + coalesce(accessible_fares_and_fees, 0) AS fares
    FROM raw.ontario_municipal_transit
), usable AS (
    SELECT *, fares / operating_cost AS share_from_fares, (operating_cost - fares) / nullif(trips, 0) AS net_cost_per_trip
    FROM y WHERE operating_cost > 0 AND fares <= operating_cost
), base AS (
    SELECT municipality_id, avg(share_from_fares) AS base_share FROM usable WHERE year BETWEEN {base_first} AND {base_last}
    GROUP BY ALL HAVING count(*) >= 3
), peers AS (
    SELECT year, median(net_cost_per_trip) AS middle_net_cost, quantile_cont(net_cost_per_trip, {quantile}) AS high_net_cost,
        median(share_from_fares) AS middle_share, count(*) AS services
    FROM usable WHERE trips >= {min_trips} GROUP BY ALL
)
SELECT u.*, base_share, middle_net_cost, high_net_cost, middle_share, services
FROM usable u LEFT JOIN base USING (municipality_id) JOIN peers USING (year) WHERE trips >= {min_trips};
