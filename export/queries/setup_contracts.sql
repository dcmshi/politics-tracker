-- TEMP TABLE contracts: core.contracts with fiscal year and a vendor key, minus three
-- Toronto awards whose amounts look like data-entry errors (see suspect_awards.sql).
--
-- * year_start: April 1 (federal) or January 1 (Toronto) of the year the contract was signed.
-- * vendor_key: see setup_vendor_key.sql. vendor_name is only tidied, for display. Where a name is not there,
--   vendor_name_kind and organization_name_kind say why (setup_named.sql).
-- A contract's whole current value counts in the year it was signed, even if it runs
-- for decades. Values are commitments or ceilings, not payments.
CREATE OR REPLACE TEMP TABLE contracts AS
WITH vendors AS (  -- keys are slow to make, and most vendors have many contracts
    SELECT vendor, trim(regexp_replace(vendor, '\s+', ' ', 'g'), ' /-') AS vendor_name, vendor_key(vendor) AS vendor_key
    FROM (SELECT DISTINCT vendor FROM named_contracts WHERE vendor IS NOT NULL)
)
SELECT c.*, vendor_name, CASE WHEN level = 'toronto' THEN date_trunc('year', contract_date)::DATE
         ELSE make_date(year(contract_date - INTERVAL 3 MONTH), 4, 1) END AS year_start, vendor_key
FROM named_contracts c LEFT JOIN vendors USING (vendor)
WHERE NOT EXISTS (SELECT 1 FROM suspect_awards s
                  WHERE s.contract_id = c.contract_id AND s.value = c.value AND c.level = 'toronto');
