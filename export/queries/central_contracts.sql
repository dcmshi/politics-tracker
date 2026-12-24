-- The central buying department's contracts above $above by fiscal year of award and method: count
-- and value. Only years the list covers from their first day to their last.
WITH covered AS (
    SELECT min(award_date) AS first, max(award_date) FILTER (award_date <= $last_day) AS last FROM central_contracts
)
SELECT year_start, method, count(*) AS contracts, sum(value) AS value
FROM central_contracts, covered
WHERE value > $above AND year_start >= first AND make_date(year(year_start) + 1, 3, 31) <= last
GROUP BY ALL ORDER BY year_start, method;
