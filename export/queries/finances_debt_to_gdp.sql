-- The federal accumulated deficit as a share of the economy, as Finance Canada works it out. The same
-- share is not published for one province, so there is none for Ontario.
SELECT make_date(left(fiscal_year, 4)::INTEGER, 4, 1) AS year_start, value / 100 AS share
FROM raw.fiscal_reference_tables
WHERE table_number = 2 AND item = 'Accumulated deficit' AND value IS NOT NULL ORDER BY year_start;
