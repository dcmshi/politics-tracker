-- Both transit tests for every service compared in the year $year, the lowest cost first.
SELECT *, base_share - share_from_fares AS fall, base_share - share_from_fares > $fare_share_fall AS below_past,
    net_cost_per_trip > high_net_cost AS above_peers
FROM transit_tests WHERE year = $year ORDER BY net_cost_per_trip, municipality_id;
