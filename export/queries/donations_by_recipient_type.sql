-- Contributions by kind of recipient and year. Each kind is a sum of its own: riding associations
-- and parties pass money between themselves, so the kinds are not added up.
SELECT level, recipient_type, year, sum(amount) AS amount, count(DISTINCT recipient) AS recipients,
    count(*) AS entries, bool_or(return_status = 'interim') AS is_interim
FROM core.donations WHERE NOT counted_elsewhere AND level = $level
GROUP BY ALL ORDER BY year, recipient_type;
