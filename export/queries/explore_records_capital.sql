-- The largest projects in the City's capital plan for each year, per division. Budgeted
-- spending in that year, which is on top of the operating budget.
WITH projects AS (
    SELECT n.organization_id, s.period_start AS year_start, s.program, sum(s.amount) AS amount
    FROM core.spending s JOIN core.organization_names n ON n.level = s.level AND n.published_name = s.organization
    WHERE s.source = 'toronto.capital_budget' AND s.level = $level AND n.organization_id IS NOT NULL
    GROUP BY ALL HAVING sum(s.amount) > 0
), ranked AS (
    SELECT *, row_number() OVER (PARTITION BY organization_id, year_start ORDER BY amount DESC, program) AS place,
        count(*) OVER (PARTITION BY organization_id, year_start) AS total_count,
        sum(amount) OVER (PARTITION BY organization_id, year_start) AS total_amount
    FROM projects
)
SELECT organization_id, year_start, total_count, total_amount, NULL AS date, coalesce(program, 'Not stated') AS name, NULL AS name_name_kind,
    NULL AS description,
    amount, NULL AS original_amount, NULL AS end_date, NULL AS detail, NULL AS reference
FROM ranked WHERE place <= $shown ORDER BY organization_id, year_start, place;
