-- The largest contracts of each level, so the table's government filter has rows for both.
-- cut keeps only rows that can make the list, which saves sorting a million others.
WITH cut AS (
    SELECT level, list_min(CASE WHEN level = 'federal' THEN max(value, 1500) ELSE max(value, 500) END) AS least
    FROM contracts GROUP BY level
)
SELECT level, contract_id, organization, vendor_name AS vendor, left(description, 160) AS description,
    contract_date, value, original_value, procurement_method, number_of_bids
FROM contracts c JOIN cut USING (level) WHERE value >= least
QUALIFY row_number() OVER (PARTITION BY level ORDER BY value DESC, contract_id, contract_date, vendor, c.description, organization)
    <= CASE WHEN level = 'federal' THEN 1500 ELSE 500 END
ORDER BY value DESC, level, contract_id, contract_date, vendor, c.description, organization;
