-- MPs' expense lines by kind of purchase and quarter, all offices together.
SELECT period_start, kind_of_purchase, sum(amount) AS amount
FROM office_purchases WHERE role = 'mp' GROUP BY ALL ORDER BY period_start, kind_of_purchase;
