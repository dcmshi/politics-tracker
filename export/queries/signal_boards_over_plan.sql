-- School boards that spent at least $board_over more than they had planned in $board_years or more of the newest
-- $board_window school years: one row per year above it. The case says how many of the other boards were as far
-- over in that year, because some years lift nearly all of them, and how the board's year ended.
-- other_metric and other_amount are the same overrun less what the board took in above its plan: what no extra money covered.
WITH lines AS (
    SELECT level, organization, period_start AS year_start, item, amount, measure
    FROM core.finances WHERE source = $source AND item IN ('Total Expense Category', 'Total Revenue Category', 'Annual Surplus (Deficit)')
), boards AS (
    SELECT level, organization, year_start,
        sum(amount) FILTER (item = 'Total Expense Category' AND measure = 'budget') AS planned,
        sum(amount) FILTER (item = 'Total Expense Category' AND measure = 'actual') AS spent,
        coalesce(sum(amount) FILTER (item = 'Total Revenue Category' AND measure = 'actual')
            - sum(amount) FILTER (item = 'Total Revenue Category' AND measure = 'budget'), 0) AS extra_revenue,
        sum(amount) FILTER (item = 'Annual Surplus (Deficit)' AND measure = 'actual') AS surplus
    FROM lines GROUP BY ALL HAVING planned >= $min_plan AND spent IS NOT NULL
), tested AS (
    SELECT *, spent / planned - 1 AS over_plan, over_plan >= $board_over AS is_over,
        greatest(spent - planned - greatest(extra_revenue, 0), 0) AS uncovered,
        count(*) OVER (PARTITION BY year_start) AS boards, count(*) FILTER (over_plan >= $board_over) OVER (PARTITION BY year_start) AS boards_over
    FROM boards WHERE year_start > (SELECT max(year_start) FROM boards) - to_years($board_window::INTEGER)
), raised AS (
    SELECT * FROM tested WHERE is_over QUALIFY count(*) OVER (PARTITION BY level, organization) >= $board_years
)
SELECT level, organization AS organization_id, NULL AS program, 'Education' AS sector, year_start, NULL AS award_year_start,
    over_plan AS metric, spent - planned AS amount, planned AS base_amount, NULL AS count, NULL AS base_count,
    'Other boards that year' AS case_name,
    format('{:d} of {:d} were as far over their plans', boards_over - 1, boards - 1)
        || CASE WHEN surplus IS NULL THEN '' WHEN surplus < 0 THEN '. This board ended the year short' ELSE '. This board took in as much as it spent, or more' END
        AS case_detail,
    max(uncovered / planned) OVER (PARTITION BY level, organization) AS other_metric,
    sum(uncovered) OVER (PARTITION BY level, organization) AS other_amount
FROM raised ORDER BY ALL;
