-- Last day of the newest month that looks fully reported, per level. Federal contracts
-- are published quarterly, so a few early rows for later months must not count.
WITH months AS (
    SELECT level, date_trunc('month', contract_date)::DATE AS month, count(*) AS n
    FROM contracts WHERE contract_date IS NOT NULL GROUP BY ALL
), usual AS (
    SELECT level, median(n) AS typical FROM months
    WHERE month >= (SELECT max(month) FROM months) - INTERVAL 3 YEAR GROUP BY level
)
SELECT level, last_day(max(month)) AS through
FROM months JOIN usual USING (level) WHERE n >= typical * 0.3 GROUP BY level;
