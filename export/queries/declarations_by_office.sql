-- Penalties and compliance orders by the kind of office held. Roles are published in hundreds of wordings.
SELECT {office} AS office, count(*) FILTER (kind = 'penalty') AS penalties, count(*) FILTER (kind = 'order') AS orders,
    sum(value) AS amount, min(disclosed_date) AS first_day, max(disclosed_date) AS last_day
FROM declarations WHERE kind IN ('penalty', 'order') GROUP BY ALL ORDER BY penalties DESC, orders DESC, office;
