-- Contracts of one level and period that name no vendor: in every total, in no ranking of vendors.
SELECT count(*) AS contracts, coalesce(sum(value), 0) AS value
FROM contracts WHERE level = $level AND year_start BETWEEN $first AND $last AND coalesce(vendor_key, '') = '';
