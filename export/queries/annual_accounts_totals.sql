-- Total actual spending and revenue per year in one source of yearly accounts.
-- $source is legislatures.fir_toronto or ontario.ministry_statements, never both.
SELECT period_start AS year_start,
    sum(amount) FILTER (measure = 'actual') AS spending,
    sum(amount) FILTER (measure = 'revenue') AS revenue
FROM core.spending WHERE source = $source AND grain = 'year' AND measure IN ('actual', 'revenue')
GROUP BY ALL ORDER BY year_start;
