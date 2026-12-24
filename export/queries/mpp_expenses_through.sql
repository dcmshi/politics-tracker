-- Newest month with a normal number of MPP claims.
SELECT max(month) AS month FROM (
    SELECT date_trunc('month', period_start)::DATE AS month FROM core.expenses WHERE role = 'mpp'
    GROUP BY ALL HAVING count(*) >= 50);
