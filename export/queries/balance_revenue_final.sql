-- What a whole government took in, in its audited accounts ($source): the total of each year and, where its annual report
-- is loaded ($report), the same total by line. Only years whose lines add up to the total have them.
WITH totals AS (
    SELECT period_start AS year_start, any_value(amount) AS amount
    FROM core.finances WHERE source = $source AND level = $level AND item = $total AND statement IN ('Revenues', 'Ontario')
    GROUP BY ALL HAVING amount IS NOT NULL
), lines AS (
    SELECT period_start AS year_start, item, sum(amount) AS amount
    FROM core.finances WHERE source = $report AND level = $level AND statement = 'Revenue by source' AND amount IS NOT NULL GROUP BY ALL
), whole AS (
    SELECT year_start FROM lines JOIN totals USING (year_start)
    GROUP BY year_start HAVING abs(sum(lines.amount) - any_value(totals.amount)) < 1e6
)
SELECT year_start, item, amount FROM lines JOIN whole USING (year_start)
UNION ALL
SELECT year_start, NULL, amount FROM totals WHERE year_start NOT IN (SELECT year_start FROM whole)
ORDER BY year_start, item;
