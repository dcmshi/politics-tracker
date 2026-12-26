-- The largest grants and contributions signed in each year, per organization. Whole
-- multi-year values, counted in the year of the agreement. The program is left out where the description is the same text.
WITH dated AS (
    SELECT g.*, n.organization_id, make_date(year(agreement_date - INTERVAL 3 MONTH), 4, 1) AS year_start
    FROM named_grants g JOIN core.organization_names n ON n.level = g.level AND n.published_name = g.organization
    WHERE g.level = $level AND n.organization_id IS NOT NULL AND agreement_date IS NOT NULL
), ranked AS (
    SELECT *, row_number() OVER (PARTITION BY organization_id, year_start
            ORDER BY value DESC NULLS LAST, grant_id, recipient) AS place,
        count(*) OVER (PARTITION BY organization_id, year_start) AS total_count,
        sum(value) OVER (PARTITION BY organization_id, year_start) AS total_amount
    FROM dated
)
SELECT organization_id, year_start, total_count, total_amount, agreement_date AS date, recipient AS name, recipient_name_kind AS name_name_kind,
    coalesce(description, program) AS description, value AS amount, NULL AS original_amount, end_date,
    nullif(program, coalesce(description, program)) AS detail, grant_id AS reference
FROM ranked WHERE place <= $shown ORDER BY organization_id, year_start, place;
