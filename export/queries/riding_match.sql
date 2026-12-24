-- How many grants could be tied to a member, by year and reason.
SELECT year_start, outcome, count(*) AS grants, coalesce(sum(value), 0) AS value
FROM riding_grants GROUP BY ALL ORDER BY year_start, outcome;
