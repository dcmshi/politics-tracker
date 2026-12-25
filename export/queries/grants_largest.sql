-- The largest grant agreements of each level. Toronto's have no id, so the other columns settle ties.
-- cut keeps only rows that can make the list, which saves sorting a million others.
-- possible_duplicate_of: see setup_possible_duplicates.sql.
WITH cut AS (
    SELECT level, list_min(CASE WHEN level = 'federal' THEN max(value, 1200) ELSE max(value, 300) END) AS least
    FROM named_grants GROUP BY level
), largest AS (
    SELECT g.* FROM named_grants g JOIN cut USING (level) WHERE value >= least
    QUALIFY row_number() OVER (PARTITION BY level ORDER BY value DESC, grant_id, agreement_date DESC, recipient, organization, program)
        <= CASE WHEN level = 'federal' THEN 1200 ELSE 300 END
)
SELECT g.level, grant_id, g.organization, left(program, 140) AS program, recipient, recipient_name_kind, recipient_province,
    agreement_date, g.value, d.other_reference AS possible_duplicate_of
FROM largest g LEFT JOIN possible_duplicates d ON d.kind = 'grants' AND d.level = g.level AND d.reference = g.grant_id
ORDER BY g.value DESC, g.level, grant_id, agreement_date DESC, recipient, g.organization, program;
