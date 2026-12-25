-- The TTC's trips by year: its own count to 2019, then the City's return to the Province, which gives the same number in
-- the years both have.
SELECT year(period_date) AS year, value AS trips, 'transport.ttc_ridership' AS source
FROM core.reference_series WHERE source = 'transport.ttc_ridership'
UNION ALL SELECT year, trips, 'transport.municipal_transit' FROM raw.ontario_municipal_transit
WHERE municipality_id = $municipality_id AND trips IS NOT NULL
    AND year > (SELECT coalesce(max(year(period_date)), 0) FROM core.reference_series WHERE source = 'transport.ttc_ridership')
ORDER BY year;
