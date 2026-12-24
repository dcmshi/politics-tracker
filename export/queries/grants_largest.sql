-- The largest grant agreements of each level. Toronto's have no id, so the other columns settle ties.
-- cut keeps only rows that can make the list, which saves sorting a million others.
WITH cut AS (
    SELECT level, list_min(CASE WHEN level = 'federal' THEN max(value, 1200) ELSE max(value, 300) END) AS least
    FROM core.grants GROUP BY level
)
SELECT level, grant_id, organization, left(program, 140) AS program, recipient, recipient_province,
    agreement_date, value
FROM core.grants JOIN cut USING (level) WHERE value >= least
QUALIFY row_number() OVER (PARTITION BY level ORDER BY value DESC, grant_id, agreement_date DESC, recipient, organization, program)
    <= CASE WHEN level = 'federal' THEN 1200 ELSE 300 END
ORDER BY value DESC, level, grant_id, agreement_date DESC, recipient, organization, program;
