-- TEMP VIEW annual_spending: one row per level, source, fiscal year, organization,
-- program and sector, with the year's budget and actual side by side.
--
-- Rows with no organization (Fiscal Monitor, StatCan by-function) are left out:
-- they are totals of the same money. Revenue lines are left out, so amounts are gross.
-- * actual: if a source ever publishes several grains, only the coarsest is used.
-- * is_complete: the actuals cover all 4 quarters (or 12 months) of the year.
-- * budget: 'authority' (money approved by year end) if published, else 'budget',
--   else 'planned'. budget_measure says which.
-- Sources repeat each other's dollars: always filter on ONE source.
CREATE OR REPLACE TEMP VIEW annual_spending AS
WITH detail AS (
    SELECT *, CASE grain WHEN 'year' THEN 1 WHEN 'quarter' THEN 4 WHEN 'month' THEN 12 END AS periods_needed,
        CASE measure WHEN 'authority' THEN 1 WHEN 'budget' THEN 2 WHEN 'planned' THEN 3 END AS budget_rank,
        CASE WHEN level = 'toronto' THEN date_trunc('year', period_start)::DATE
             ELSE make_date(year(period_start - INTERVAL 3 MONTH), 4, 1) END AS year_start
    FROM core.spending
    WHERE organization IS NOT NULL
      AND source NOT LIKE 'reference.%'
      AND measure IN ('actual', 'authority', 'budget', 'planned')
      AND coalesce(category, '') NOT ILIKE '%revenue%'
), chosen AS (
    SELECT level, source, fiscal_year,
        min(periods_needed) FILTER (measure = 'actual') AS actual_periods,
        min(budget_rank) AS budget_rank
    FROM detail GROUP BY ALL
), coverage AS (
    SELECT level, source, fiscal_year, count(DISTINCT period_start) AS periods
    FROM detail JOIN chosen USING (level, source, fiscal_year)
    WHERE measure = 'actual' AND periods_needed = actual_periods GROUP BY ALL
)
SELECT d.level, d.source, d.fiscal_year, d.year_start, d.organization, d.program,
    coalesce(d.sector, 'Other') AS sector,
    sum(d.amount) FILTER (d.measure = 'actual' AND d.periods_needed = c.actual_periods) AS actual,
    sum(d.amount) FILTER (d.budget_rank = c.budget_rank) AS budget,
    any_value(CASE c.budget_rank WHEN 1 THEN 'authority' WHEN 2 THEN 'budget' WHEN 3 THEN 'planned' END) AS budget_measure,
    coalesce(any_value(v.periods) >= any_value(c.actual_periods), false) AS is_complete
FROM detail d
JOIN chosen c USING (level, source, fiscal_year)
LEFT JOIN coverage v USING (level, source, fiscal_year)
GROUP BY ALL;
