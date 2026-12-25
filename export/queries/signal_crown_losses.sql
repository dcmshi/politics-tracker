-- Crown corporations with a net loss above $min_loss in $loss_years or more of the newest $loss_window years: one
-- row per year of loss. Net income is the publisher's: revenue, money from the government included, less costs.
-- So a corporation that lives on public money is not here because of that money, only if its costs were above it.
WITH results AS (
    SELECT level, organization, period_start AS year_start, any_value(statement) LIKE 'Self-supporting%' AS is_self_supporting,
        sum(amount) FILTER (item = 'Net income (loss)') AS net_income, sum(amount) FILTER (item = 'Expenses') AS costs,
        coalesce(sum(amount) FILTER (item = 'Revenues' AND detail LIKE 'Government%'), 0) AS from_government
    FROM core.finances
    WHERE source = $source AND statement LIKE '%: results' AND organization NOT LIKE '%adjustments' AND organization NOT LIKE 'Conversion to%'
    GROUP BY ALL
), losses AS (
    SELECT * FROM results
    WHERE net_income < -$min_loss AND year_start > (SELECT max(year_start) FROM results) - to_years($loss_window::INTEGER)
    QUALIFY count(*) OVER (PARTITION BY level, organization) >= $loss_years
), named AS (
    SELECT *, sum(from_government) OVER (PARTITION BY level, organization) AS received,
        bool_and(is_self_supporting) OVER (PARTITION BY level, organization) AS pays_its_way
    FROM losses
)
SELECT l.level, coalesce(n.organization_id, organization) AS organization_id, NULL AS program, year_start, NULL AS award_year_start,
    -net_income / nullif(costs, 0) AS metric, -net_income AS amount, costs AS base_amount, NULL AS count, NULL AS base_count,
    CASE WHEN pays_its_way THEN 'Meant to pay its own way' ELSE 'Depends on money from Parliament' END AS case_name,
    CASE WHEN received > 0 THEN 'The loss is what was left after ' || CASE WHEN received >= 1e9 THEN printf('$%.1f billion', received / 1e9)
        ELSE printf('$%.0f million', received / 1e6) END || ' from the government and its other bodies in these years' END AS case_detail,
    organization AS case_id
FROM named l LEFT JOIN core.organization_names n ON n.level = l.level AND n.published_name = l.organization
ORDER BY ALL;
