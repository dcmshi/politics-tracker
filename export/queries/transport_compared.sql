-- What each trip cost beyond fares in the newest year, for every Ontario municipality whose transit carried at
-- least $min_trips trips in one of the newest three years. Counted as in transport_transit_costs.sql.
-- status: "usable"; "fares above cost" for a return that cannot be right; "not filed" for one that is missing
-- or lacks a line in the newest year. Only usable ones are compared; the others are named.
WITH newest AS (
    SELECT max(year) AS year FROM raw.ontario_municipal_transit WHERE municipality_id = $municipality_id AND trips > 0
), y AS (
    SELECT year, municipality_id, municipality, trips,
        expenses + coalesce(accessible_expenses, 0) - coalesce(amortization, 0) - coalesce(accessible_amortization, 0)
            - coalesce(interest, 0) AS operating_cost,
        fares_and_fees + coalesce(accessible_fares_and_fees, 0) AS fares
    FROM raw.ontario_municipal_transit
), large AS (
    SELECT municipality_id, arg_max(municipality, y.year) AS municipality
    FROM y, newest WHERE y.year BETWEEN newest.year - 2 AND newest.year
    GROUP BY ALL HAVING max(trips) >= $min_trips
)
SELECT make_date(newest.year, 1, 1) AS year_start, municipality_id, large.municipality, y.trips, y.operating_cost, y.fares,
    (operating_cost - fares) / nullif(trips, 0) AS net_cost_per_trip, fares / nullif(operating_cost, 0) AS share_from_fares,
    CASE WHEN coalesce(trips, 0) = 0 OR coalesce(operating_cost, 0) <= 0 OR fares IS NULL THEN 'not filed'
         WHEN fares > operating_cost THEN 'fares above cost' ELSE 'usable' END AS status
FROM large CROSS JOIN newest LEFT JOIN y USING (municipality_id, year)
WHERE coalesce(y.trips, 0) = 0 OR y.trips >= $min_trips
ORDER BY net_cost_per_trip NULLS LAST, municipality_id;
