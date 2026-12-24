-- One source's yearly totals by sector, gross of revenue. Used for Toronto, which has no
-- by-function data: its operating budget is sorted into sectors by division.
SELECT year_start, sector, sum(actual) AS actual, sum(budget) AS budget
FROM annual_spending WHERE source = $source GROUP BY ALL ORDER BY year_start, sector;
