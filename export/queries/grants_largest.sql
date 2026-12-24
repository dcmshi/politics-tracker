-- The largest grant agreements of each level.
SELECT level, grant_id, organization, left(program, 140) AS program, recipient, recipient_province,
    agreement_date, value
FROM core.grants WHERE value IS NOT NULL
QUALIFY row_number() OVER (PARTITION BY level ORDER BY value DESC, grant_id)
    <= CASE WHEN level = 'federal' THEN 1200 ELSE 300 END
ORDER BY value DESC, grant_id;
