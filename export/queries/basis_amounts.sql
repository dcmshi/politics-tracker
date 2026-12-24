-- One way of counting (export/sources.py, BASES): dollars by government, complete year and
-- sector. Interest on debt is its own sector in every one of them, so it can be compared.
WITH found AS (
    SELECT level, period_start, amount, CASE grain WHEN 'year' THEN 1 WHEN 'quarter' THEN 4 ELSE 12 END AS periods_needed,
        CASE WHEN level = 'toronto' THEN date_trunc('year', period_start)::DATE
             ELSE make_date(year(period_start - INTERVAL 3 MONTH), 4, 1) END AS year_start,
        CASE WHEN category IN ('Public debt charges', 'Interest on Long Term Debt') THEN 'Debt charges' ELSE sector END AS sector
    FROM core.spending
    WHERE source = $source AND measure = $measure AND NOT list_contains($leaves_out::VARCHAR[], coalesce(category, ''))
), complete AS (  -- the coarsest grain published for the year, with every period of it there
    SELECT level, year_start, min(periods_needed) AS periods_needed FROM found GROUP BY ALL
), counted AS (
    SELECT level, year_start FROM found JOIN complete USING (level, year_start, periods_needed)
    GROUP BY level, year_start, periods_needed HAVING count(DISTINCT period_start) >= periods_needed
)
SELECT level, year_start, sector, sum(amount) AS amount
FROM found JOIN complete USING (level, year_start, periods_needed) JOIN counted USING (level, year_start)
GROUP BY ALL ORDER BY level, year_start, sector;
