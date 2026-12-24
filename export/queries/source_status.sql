-- Newest load of each source, with its row count, the newest day in the data, and how many of
-- its records are dated after they were loaded.
WITH newest AS (
    SELECT source, core_table, arg_max(row_count, loaded_at) AS row_count, max(loaded_at)::DATE AS loaded_at
    FROM core.load_log GROUP BY ALL
), days AS (
    SELECT source, core_table, max(day) FILTER (NOT is_ahead) AS data_through,
        coalesce(sum(records) FILTER (is_ahead), 0)::BIGINT AS dated_ahead
    FROM record_days GROUP BY ALL
)
SELECT n.source, n.core_table, n.row_count, n.loaded_at, d.data_through, coalesce(d.dated_ahead, 0) AS dated_ahead
FROM newest n LEFT JOIN days d USING (source, core_table)
WHERE n.row_count > 0
UNION ALL  -- sources of totals, which fill no standard table and so are not in the load log
SELECT source, core_table, sum(records)::BIGINT, NULL, max(day), 0
FROM record_days WHERE core_table LIKE 'raw.%' GROUP BY ALL
ORDER BY source, core_table;
