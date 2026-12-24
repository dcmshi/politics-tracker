-- Last day of the newest month that looks fully reported, per level. Federal contracts are
-- published quarterly, so a few early rows for later months must not count, and a month
-- still in progress when the data was fetched does not count either.
WITH months AS (
    SELECT level, date_trunc('month', contract_date)::DATE AS month, count(*) AS n
    FROM contracts WHERE contract_date IS NOT NULL GROUP BY ALL
), usual AS (
    SELECT level, median(n) AS typical FROM months
    WHERE month >= (SELECT max(month) FROM months) - INTERVAL 3 YEAR GROUP BY level
), newest AS (
    SELECT level, max(contract_date) AS newest_date FROM contracts GROUP BY level
)
SELECT level, last_day(max(month)) AS through
FROM months JOIN usual USING (level) JOIN newest USING (level)
WHERE n >= typical * 0.3 AND last_day(month) <= newest_date + INTERVAL 3 DAY
GROUP BY level ORDER BY level;
