-- TEMP TABLE record_days: how many records each source has per day, whatever table they are in.
-- * is_ahead: dated after the data was loaded, which an actual record cannot be. Budgets and plans
--   are not records, so they never are.
-- * year_start: first day of the fiscal year (calendar year for Toronto, pay lists and series). Yearly
--   lines of a statement say themselves when their year starts: see _record_tables in export/common.py.
-- * spending counts actual figures, or budgets for a source that publishes nothing else for
--   recent years or at all, or revenue for a source of nothing but revenue.
CREATE OR REPLACE TEMP TABLE record_days AS
WITH loaded AS (
    SELECT coalesce(max(loaded_at)::DATE, DATE '9999-12-31') AS last_day FROM core.load_log
), dated AS (
    SELECT NULL::VARCHAR AS source, NULL::VARCHAR AS core_table, NULL::VARCHAR AS level, NULL::DATE AS day,
        0::BIGINT AS records, true AS is_record
    {records}
    UNION ALL SELECT b.source, 'core.vote_ballots', b.level, v.vote_date, count(*), true
    FROM core.vote_ballots b JOIN core.votes v USING (level, vote_id) GROUP BY ALL
    UNION ALL SELECT source, 'core.public_salaries', NULL, make_date(year, 12, 31), count(*), false FROM core.public_salaries GROUP BY ALL
    UNION ALL SELECT source, 'core.staffing', level, period_end, count(*), false FROM core.staffing
    WHERE measure = 'actual' GROUP BY ALL
    UNION ALL SELECT source, 'core.reference_series', NULL, period_date, count(*), false FROM core.reference_series GROUP BY ALL
    UNION ALL SELECT source, 'core.spending', level, period_end, count(*), false FROM core.spending
    WHERE measure = CASE WHEN source NOT IN (SELECT source FROM core.spending WHERE measure <> 'revenue') THEN 'revenue'
        WHEN source IN ({budgets}) OR source NOT IN (SELECT source FROM core.spending WHERE measure = 'actual')
        THEN 'budget' ELSE 'actual' END GROUP BY ALL
)
SELECT source, core_table, day, records, is_record AND day > last_day AS is_ahead,
    CASE WHEN level IN ('federal', 'ontario', 'from April') THEN make_date(year(day - INTERVAL 3 MONTH), 4, 1)
         WHEN level = 'from September' THEN make_date(year(day) - 1, 9, 1)
         ELSE date_trunc('year', day)::DATE END AS year_start
FROM dated CROSS JOIN loaded WHERE day IS NOT NULL;
