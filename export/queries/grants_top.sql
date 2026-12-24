-- Federal grants over the period, grouped by the column named {column}.
-- "Batch report" rows are left out when ranking recipients: they are a department's
-- yearly total for thousands of unnamed people, not one recipient.
SELECT coalesce(mode({column} ORDER BY {column}), 'Not stated') AS label, sum(value) AS value, count(*) AS grants
FROM core.grants
WHERE level = 'federal' AND agreement_date >= $first AND agreement_date < $last + INTERVAL 1 YEAR
  AND ({column} IS NOT NULL OR '{column}' = 'recipient_type')
  AND NOT ('{column}' = 'recipient' AND recipient ILIKE 'batch report%')
GROUP BY upper(strip_accents({column})) ORDER BY value DESC, label LIMIT 15;
