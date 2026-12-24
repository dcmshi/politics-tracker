-- TEMP TABLE contracts: core.contracts with fiscal year and a vendor key, minus three
-- Toronto awards whose amounts look like data-entry errors (see suspect_awards.sql).
--
-- * year_start: April 1 (federal) or January 1 (Toronto) of the year the contract was signed.
-- * vendor_key: name in capitals without accents, punctuation or legal suffixes, so
--   "Vancouver Shipyards Co Ltd" and "VANCOUVER SHIPYARDS CO. LTD." are one vendor.
--   vendor_name is only tidied, for display. Different subsidiaries, and names spelled differently in other ways, stay separate.
-- A contract's whole current value counts in the year it was signed, even if it runs
-- for decades. Values are commitments or ceilings, not payments.
CREATE OR REPLACE TEMP TABLE contracts AS
SELECT *,
    trim(regexp_replace(vendor, '\s+', ' ', 'g'), ' /-') AS vendor_name,
    CASE WHEN level = 'toronto' THEN date_trunc('year', contract_date)::DATE
         ELSE make_date(year(contract_date - INTERVAL 3 MONTH), 4, 1) END AS year_start,
    array_to_string(list_filter(
        string_split_regex(trim(regexp_replace(upper(strip_accents(vendor)), '[^A-Z0-9& ]', '', 'g')), ' +'),
        lambda word: word NOT IN ('THE', 'INC', 'INCORPORATED', 'LTD', 'LIMITED', 'LTEE', 'LIMITEE', 'CORP', 'CORPORATION',
                                  'CO', 'COMPANY', 'LLP', 'LP', 'ULC', 'PARTNERSHIP')), ' ') AS vendor_key
FROM core.contracts c
WHERE NOT EXISTS (SELECT 1 FROM suspect_awards s
                  WHERE s.contract_id = c.contract_id AND s.value = c.value AND c.level = 'toronto');
