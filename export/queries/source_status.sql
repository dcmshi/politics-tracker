-- Newest load of each source, with its row count and the newest period in the data. For
-- spending that is the newest actual figure, or budget where there is no actual. Dates
-- later than the load (plans, or typing errors) are ignored, except for a budget year.
WITH newest AS (
    SELECT source, core_table, arg_max(row_count, loaded_at) AS row_count, max(loaded_at)::DATE AS loaded_at
    FROM core.load_log GROUP BY ALL
), load_day AS (
    SELECT max(loaded_at)::DATE AS today FROM core.load_log
), through AS (
    SELECT source, 'core.spending' AS core_table,
        CASE WHEN source = 'toronto.operating_budget' THEN max(period_end)
             ELSE coalesce(max(period_end) FILTER (measure = 'actual'), max(period_end)) END AS d
    FROM core.spending GROUP BY source
    UNION ALL SELECT source, 'core.contracts', max(contract_date) FROM core.contracts WHERE contract_date <= (SELECT today FROM load_day) GROUP BY ALL
    UNION ALL SELECT source, 'core.grants', max(agreement_date) FROM core.grants WHERE agreement_date <= (SELECT today FROM load_day) GROUP BY ALL
    UNION ALL SELECT source, 'core.payments', max(period_end) FROM core.payments GROUP BY ALL
    UNION ALL SELECT source, 'core.expenses', max(period_end) FROM core.expenses WHERE period_end <= (SELECT today FROM load_day) GROUP BY ALL
    UNION ALL SELECT source, 'core.public_salaries', make_date(max(year), 12, 31) FROM core.public_salaries GROUP BY ALL
    UNION ALL SELECT source, 'core.bills', max(latest_date) FROM core.bills GROUP BY ALL
    UNION ALL SELECT source, 'core.votes', max(vote_date) FROM core.votes GROUP BY ALL
    UNION ALL SELECT b.source, 'core.vote_ballots', max(v.vote_date) FROM core.vote_ballots b JOIN core.votes v USING (level, vote_id) GROUP BY ALL
    UNION ALL SELECT source, 'core.reference_series', max(period_date) FROM core.reference_series GROUP BY ALL
)
SELECT n.source, n.core_table, n.row_count, n.loaded_at, t.d AS data_through
FROM newest n LEFT JOIN through t USING (source, core_table)
WHERE n.row_count > 0 ORDER BY n.source, n.core_table;
