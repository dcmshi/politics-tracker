-- A whole government, not one of its programs: years in which interest took a larger share of revenue than the year
-- before for the $rising_years-th year in a row. organization_id is NULL for that. amount is what the rise over those
-- years comes to. $since is the last change in how the lines are counted: no rise is worked out across it.
WITH shares AS (
    SELECT period_start AS year_start, sum(amount) FILTER (item = $interest) / sum(amount) FILTER (item = $revenue) AS share,
        sum(amount) FILTER (item = $revenue) AS revenue
    -- The federal tables repeat both lines in other statements.
    FROM core.finances
    WHERE source = $source AND level = $level AND item IN ($interest, $revenue) AND period_start >= $since
      AND statement IN ('Revenues', 'Expenses', 'Ontario')
    GROUP BY ALL HAVING share IS NOT NULL
), rises AS (
    SELECT *, share > lag(share) OVER by_year AND lag(year_start) OVER by_year = year_start - INTERVAL 1 YEAR AS rose
    FROM shares WINDOW by_year AS (ORDER BY year_start)
), runs AS (
    SELECT *, count(*) FILTER (rose) OVER last_years AS in_a_row, lag(share, $rising_years::INTEGER) OVER (ORDER BY year_start) AS before
    FROM rises WINDOW last_years AS (ORDER BY year_start ROWS BETWEEN $rising_years::INTEGER - 1 PRECEDING AND CURRENT ROW)
)
SELECT $level AS level, NULL AS organization_id, NULL AS program, year_start, NULL AS award_year_start, share - before AS metric,
    (share - before) * revenue AS amount, revenue AS base_amount, NULL AS count, NULL AS base_count,
    NULL AS case_name, NULL AS case_detail
FROM runs WHERE in_a_row = $rising_years AND year_start > (SELECT max(year_start) FROM shares) - to_years($rising_window::INTEGER)
ORDER BY year_start;
