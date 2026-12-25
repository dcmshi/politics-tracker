-- Travel and hospitality of ministers, their staff and senior officials, by department and
-- fiscal year, six newest years. Not by person: names are spelled two ways, which would
-- split people's totals. One $922,199 trip in November 2015 looks like an error at the
-- source; it is excluded here in case older years are ever shown.
WITH claims AS (
    SELECT *, year(period_start - INTERVAL 3 MONTH) AS start_year
    FROM core.expenses
    WHERE source IN ('parliament.travel_expenses', 'parliament.hospitality_expenses')
      AND coalesce(period_end, period_start) <= $last_day AND NOT (category = 'travel' AND amount = 922199 AND period_start = DATE '2015-11-15')
)
SELECT start_year, organization, role,
    sum(amount) FILTER (category = 'travel') AS travel,
    sum(amount) FILTER (category = 'hospitality') AS hospitality, count(*) AS claims,
    count(*) OVER () AS total_rows
FROM claims WHERE start_year > (SELECT max(start_year) FROM claims) - 6
GROUP BY start_year, organization, role
ORDER BY start_year DESC, coalesce(travel, 0) + coalesce(hospitality, 0) DESC, organization, role LIMIT 2000;
