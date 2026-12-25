-- Largest vendors by total contract value for one level and period. The label is the
-- spelling used on the most contracts, the first in the alphabet if several are. Contracts that
-- name no vendor are counted by names_missing.sql.
SELECT mode(vendor_name ORDER BY vendor_name) AS vendor, sum(value) AS value, count(*) AS contracts
FROM contracts
WHERE level = $level AND year_start BETWEEN $first AND $last AND vendor_key <> ''
GROUP BY vendor_key ORDER BY value DESC NULLS LAST, vendor_key LIMIT 15;
