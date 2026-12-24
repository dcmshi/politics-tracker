-- Share of all records in each calendar month, over complete years.
WITH c AS (
    SELECT level, month(contract_date) AS month, count(*) AS n, sum(value) AS value
    FROM contracts
    WHERE year_start BETWEEN CASE level WHEN 'toronto' THEN $first_toronto ELSE $first END
                         AND CASE level WHEN 'toronto' THEN $last_toronto ELSE $last END
    GROUP BY ALL
), shares AS (
    SELECT level, month, n / sum(n) OVER (PARTITION BY level) AS n, value / sum(value) OVER (PARTITION BY level) AS value FROM c
), cards AS (
    SELECT month(period_start) AS month, sum(amount) AS amount
    FROM core.expenses WHERE source = 'toronto.pcards' AND year(period_start) BETWEEN year($first_toronto) AND year($last_toronto)
    GROUP BY ALL
)
SELECT m.month,
    max(n) FILTER (level = 'federal') AS federal_contract_count,
    max(s.value) FILTER (level = 'federal') AS federal_contract_value,
    max(n) FILTER (level = 'toronto') AS toronto_contract_count,
    max(s.value) FILTER (level = 'toronto') AS toronto_contract_value,
    max(k.amount) / (SELECT sum(amount) FROM cards) AS toronto_card_value
FROM (SELECT unnest(range(1, 13)) AS month) m
LEFT JOIN shares s ON s.month = m.month LEFT JOIN cards k ON k.month = m.month
GROUP BY m.month ORDER BY m.month;
