-- How often fares' share of running costs fell by $fare_share_fall or more from one year to the next before the
-- pandemic (up to $base_last), in the services compared in the newest three years. This is where the margin of the
-- signal comes from: usual_worst is the change that 1 in 20 were below.
WITH y AS (
    SELECT year, municipality_id,
        expenses + coalesce(accessible_expenses, 0) - coalesce(amortization, 0) - coalesce(accessible_amortization, 0)
            - coalesce(interest, 0) AS operating_cost,
        fares_and_fees + coalesce(accessible_fares_and_fees, 0) AS fares
    FROM raw.ontario_municipal_transit
    WHERE year <= $base_last
      AND municipality_id IN (SELECT municipality_id FROM transit_tests WHERE year > (SELECT max(year) FROM transit_tests) - 3)
), shares AS (
    SELECT year, municipality_id, fares / operating_cost AS share_from_fares FROM y WHERE operating_cost > 0 AND fares <= operating_cost
), changes AS (
    SELECT now.year, municipality_id, now.share_from_fares - before.share_from_fares AS change
    FROM shares now JOIN shares before USING (municipality_id) WHERE before.year = now.year - 1
)
SELECT count(*) AS changes, count(*) FILTER (change <= -$fare_share_fall) AS large_falls, count(DISTINCT municipality_id) AS services,
    min(year) - 1 AS first_year, max(year) AS last_year, quantile_cont(change, 0.05) AS usual_worst
FROM changes;
