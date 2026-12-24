-- How many of the central buying department's contracts above $above can also be found in the
-- departments' own disclosure. The two lists share no dependable number, so this is approximate. A
-- contract counts as found by any one of:
-- * its number, or the part before the first slash, in letters and digits only;
-- * the same day and the same value to the dollar, now or at award;
-- * the same vendor within 90 days and with a value within a quarter.
-- These are the loosest rules that still mean something. Stricter ones find fewer: in December 2026, 57%
-- with these, and 44% with whole numbers only, 30 days and a twentieth.
WITH central AS (
    SELECT contract_number, award_date, value, vendor_key(regexp_replace(supplier, ' [0-9]+$', '')) AS vendor,
        regexp_replace(upper(contract_number), '[^A-Z0-9]', '', 'g') AS whole_number,
        regexp_replace(upper(split_part(contract_number, '/', 1)), '[^A-Z0-9]', '', 'g') AS short_number
    FROM central_contracts WHERE award_date IS NOT NULL AND value > $above
), numbers AS (  -- shorter ones are not numbers of a contract
    SELECT DISTINCT regexp_replace(upper(procurement_id), '[^A-Z0-9]', '', 'g') AS number
    FROM raw.federal_contracts WHERE length(procurement_id) >= 6
), names AS (
    SELECT vendor_name, vendor_key(vendor_name) AS vendor
    FROM (SELECT DISTINCT vendor_name FROM raw.federal_contracts WHERE vendor_name IS NOT NULL)
), disclosed AS (
    SELECT DISTINCT contract_date, unnest([contract_value, original_value]) AS value, vendor
    FROM raw.federal_contracts LEFT JOIN names USING (vendor_name)
    WHERE contract_date >= (SELECT min(award_date) - 90 FROM central)
), found AS (
    SELECT contract_number FROM central WHERE whole_number IN (SELECT number FROM numbers) OR short_number IN (SELECT number FROM numbers)
    UNION
    SELECT contract_number FROM central c JOIN disclosed d ON d.contract_date = c.award_date AND abs(d.value - c.value) < 1
    UNION
    SELECT contract_number FROM central c JOIN disclosed d ON d.vendor = c.vendor AND d.vendor <> ''
        AND abs(d.contract_date - c.award_date) <= 90 AND abs(d.value - c.value) <= 0.25 * c.value
)
SELECT count(*) AS contracts, count(*) FILTER (contract_number IN (SELECT contract_number FROM found)) AS found FROM central;
