-- What each federal tax measure is estimated to cost, in the newest tax year that is not a projection
-- and the newest that is. Each is estimated alone, so the measures have no total.
WITH totals AS (
    SELECT item AS tax_measure, statement AS measure_group, period_start AS year_start, measure = 'planned' AS is_projection, amount
    FROM core.finances WHERE source = 'federal_finances.tax_expenditures' AND is_total
), newest AS (
    SELECT is_projection, max(year_start) AS year_start FROM totals GROUP BY is_projection
)
SELECT tax_measure, measure_group, min(year_start) FILTER (NOT is_projection) AS estimate_year,
    sum(amount) FILTER (NOT is_projection) AS estimate, min(year_start) FILTER (is_projection) AS projection_year,
    sum(amount) FILTER (is_projection) AS projection
FROM totals JOIN newest USING (is_projection, year_start)
GROUP BY ALL ORDER BY coalesce(estimate, projection) DESC, tax_measure;
