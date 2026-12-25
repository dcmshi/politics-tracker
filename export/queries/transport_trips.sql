-- Transit trips by month: Canada, the TTC and Metrolinx.
SELECT geography, period_date AS month, value AS trips
FROM core.reference_series WHERE source = 'transport.transit_trips' ORDER BY geography, month;
