-- What a government took in, by line, in each complete year of one source of core.spending.
-- $source is one source, never two.
WITH found AS (
    SELECT level, period_start, category, amount, CASE grain WHEN 'year' THEN 1 WHEN 'quarter' THEN 4 ELSE 12 END AS periods_needed,
        make_date(year(period_start - INTERVAL 3 MONTH), 4, 1) AS year_start
    FROM core.spending WHERE source = $source AND measure = 'revenue' AND level = $level AND amount IS NOT NULL
), complete AS (
    SELECT year_start FROM found GROUP BY year_start, periods_needed HAVING count(DISTINCT period_start) >= periods_needed
)
SELECT year_start, category AS item, sum(amount) AS amount
FROM found JOIN complete USING (year_start) GROUP BY ALL ORDER BY year_start, item;
