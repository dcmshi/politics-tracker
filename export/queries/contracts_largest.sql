-- The largest contracts of each level, so the table's government filter has rows for both.
-- cut keeps only rows that can make the list, which saves sorting a million others.
-- possible_duplicate_of: see setup_possible_duplicates.sql. One Toronto document can have several
-- winners, so its number alone does not say which one is meant.
WITH cut AS (
    SELECT level, list_min(CASE WHEN level = 'federal' THEN max(value, 1500) ELSE max(value, 500) END) AS least
    FROM contracts GROUP BY level
), largest AS (
    SELECT c.* FROM contracts c JOIN cut USING (level) WHERE value >= least
    QUALIFY row_number() OVER (PARTITION BY level ORDER BY value DESC, contract_id, contract_date, vendor_name, description, organization)
        <= CASE WHEN level = 'federal' THEN 1500 ELSE 500 END
), marked AS (
    SELECT DISTINCT level, reference, name_key, value, other_reference FROM possible_duplicates WHERE kind = 'contracts'
)
SELECT c.level, contract_id, organization, organization_name_kind, vendor_name AS vendor, vendor_name_kind, left(description, 160) AS description,
    contract_date, c.value, original_value, procurement_method, number_of_bids, m.other_reference AS possible_duplicate_of
FROM largest c
LEFT JOIN marked m ON (m.level, m.reference, m.name_key, m.value) = (c.level, c.contract_id, c.vendor_key, c.value)
ORDER BY c.value DESC, c.level, contract_id, contract_date, vendor, c.description, organization;
