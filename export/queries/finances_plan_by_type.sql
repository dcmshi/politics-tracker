-- What departments planned to spend by type at the start of the year, beside what they spent.
-- The plan is the Main Estimates only; money added during the year makes spending higher.
WITH plan AS (
    SELECT period_start AS year_start,
        -- the Estimates say "Purchased repair and maintenance"
        CASE WHEN item LIKE 'Purchased repair%' THEN 'Repair and maintenance' ELSE item END AS category, sum(amount) AS planned
    FROM core.finances
    WHERE source = 'federal_finances.main_estimates' AND statement = 'Main Estimates by type of spending' AND item NOT LIKE 'Less:%'
    GROUP BY ALL
), spent AS (
    SELECT period_start AS year_start, category, sum(amount) AS spent
    FROM core.spending WHERE source = 'federal.infobase_object' AND measure = 'actual' GROUP BY ALL
)
SELECT p.year_start, p.category, p.planned, s.spent
FROM plan p LEFT JOIN spent s ON s.year_start = p.year_start AND lower(s.category) = lower(p.category)
ORDER BY p.year_start, p.planned DESC, p.category;
