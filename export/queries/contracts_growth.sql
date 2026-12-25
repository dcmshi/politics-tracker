-- Federal contracts signed since April 2017 that at least doubled, by dollar increase.
-- Only contracts with a value at award of $min_original or more: smaller ones are often
-- placeholders (a $10,000 first entry for a $3.75M arrangement).
-- One agreement reported for two suppliers with identical amounts appears once per supplier.
SELECT level, contract_id, organization, organization_name_kind, vendor_name AS vendor, vendor_name_kind, description, contract_date,
    original_value, value, value - original_value AS increase,
    value / original_value - 1 AS growth,
    count(*) OVER () AS total_rows
FROM contracts
WHERE level = 'federal' AND year_start >= DATE '2017-04-01'
  AND original_value >= $min_original AND value >= original_value * 2
  AND value - original_value >= $min_increase
ORDER BY increase DESC, contract_id LIMIT $row_limit;
