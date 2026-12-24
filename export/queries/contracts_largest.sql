-- The largest contracts of each level, so the table's government filter has rows for both.
SELECT level, contract_id, organization, vendor_name AS vendor, left(description, 160) AS description,
    contract_date, value, original_value, procurement_method, number_of_bids
FROM contracts WHERE value IS NOT NULL
QUALIFY row_number() OVER (PARTITION BY level ORDER BY value DESC, contract_id)
    <= CASE WHEN level = 'federal' THEN 1500 ELSE 500 END
ORDER BY value DESC, contract_id;
