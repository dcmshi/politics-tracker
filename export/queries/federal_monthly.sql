-- Federal spending and revenue per month (StatCan 10-10-0133, Fiscal Monitor data).
-- Spending = program expenses + public debt charges. Unaudited.
SELECT period_start, any_value(fiscal_year) AS fiscal_year,
    sum(amount) FILTER (measure = 'actual') AS expenses,
    sum(amount) FILTER (measure = 'actual' AND category = 'Public debt charges') AS debt_charges,
    sum(amount) FILTER (measure = 'revenue') AS revenue
FROM core.spending WHERE source = 'federal.fiscal_monitor' AND grain = 'month'
GROUP BY period_start ORDER BY period_start;
