-- Federal grants over the period, grouped by the column named {column}.
-- Agreements that name no recipient, such as a department's yearly total for thousands of people, are
-- counted by names_missing.sql.
SELECT coalesce(mode({column} ORDER BY {column}), 'Not stated') AS label, sum(value) AS value, count(*) AS grants
FROM core.grants
WHERE level = 'federal' AND agreement_date >= $first AND agreement_date < $last + INTERVAL 1 YEAR
  AND ({column} IS NOT NULL OR '{column}' = 'recipient_type')
GROUP BY upper(strip_accents({column})) ORDER BY value DESC, label LIMIT 15;
