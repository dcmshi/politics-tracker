-- Newest load of each source, with its row count and the newest period in the data.
WITH newest AS (
    SELECT source, core_table, arg_max(row_count, loaded_at) AS row_count, max(loaded_at)::DATE AS loaded_at
    FROM core.load_log GROUP BY ALL
), through AS (
    SELECT source, 'core.spending' AS core_table, max(period_end) AS d FROM core.spending GROUP BY ALL
    UNION ALL SELECT source, 'core.contracts', max(contract_date) FROM core.contracts GROUP BY ALL
    UNION ALL SELECT source, 'core.grants', max(agreement_date) FROM core.grants GROUP BY ALL
    UNION ALL SELECT source, 'core.payments', max(period_end) FROM core.payments GROUP BY ALL
    UNION ALL SELECT source, 'core.expenses', max(period_end) FROM core.expenses GROUP BY ALL
    UNION ALL SELECT source, 'core.public_salaries', make_date(max(year), 12, 31) FROM core.public_salaries GROUP BY ALL
    UNION ALL SELECT source, 'core.bills', max(latest_date) FROM core.bills GROUP BY ALL
    UNION ALL SELECT source, 'core.votes', max(vote_date) FROM core.votes GROUP BY ALL
    UNION ALL SELECT b.source, 'core.vote_ballots', max(v.vote_date) FROM core.vote_ballots b JOIN core.votes v USING (level, vote_id) GROUP BY ALL
    UNION ALL SELECT source, 'core.reference_series', max(period_date) FROM core.reference_series GROUP BY ALL
)
SELECT n.source, n.core_table, n.row_count, n.loaded_at, t.d AS data_through
FROM newest n LEFT JOIN through t USING (source, core_table)
WHERE n.row_count > 0 ORDER BY n.source, n.core_table;
