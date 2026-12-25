-- One municipality's transit, by year: what running it cost, what riders paid, and the rest per trip.
-- Costs leave out depreciation and interest, as transit agencies do when they work out how much
-- of the cost fares cover. Fares leave out advertising and rent, so the net cost is
-- a little more than the subsidy. The City files transit for people with
-- disabilities apart in some years (accessible_*); both are added here, or years would not compare.
-- Trips are those on regular service, and are asked for since 2014.
WITH y AS (
    SELECT year, trips,
        expenses + coalesce(accessible_expenses, 0) - coalesce(amortization, 0) - coalesce(accessible_amortization, 0)
            - coalesce(interest, 0) AS operating_cost,
        fares_and_fees + coalesce(accessible_fares_and_fees, 0) AS fares
    FROM raw.ontario_municipal_transit WHERE municipality_id = $municipality_id
)
SELECT year, trips, operating_cost, fares, operating_cost - fares AS net_cost,
    fares / nullif(operating_cost, 0) AS share_from_fares,
    operating_cost / nullif(trips, 0) AS cost_per_trip,
    (operating_cost - fares) / nullif(trips, 0) AS net_cost_per_trip
FROM y ORDER BY year;
