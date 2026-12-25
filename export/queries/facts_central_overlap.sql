-- How many of the central buying department's contracts above $above can also be found in the
-- departments' own disclosure. The two lists share no dependable number, so this is approximate. A
-- contract counts as found by any one of:
-- * its number (and, when $short_numbers, the part before the first slash), in letters and digits only;
-- * the same day and the same value to the dollar, now or at award;
-- * the same vendor within $days days and with a value within the share $tolerance.
-- The caller runs it with strict and with loose rules and prints both, since no one rule is right: in
-- December 2026, 44% with whole numbers, 30 days and a twentieth, and 57% with short numbers, 90 days
-- and a quarter.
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
    SELECT DISTINCT contract_date, unnest([contract_value, original_value]) AS value, vendor,
        (contract_date - DATE '2000-01-01') // $days AS span
    FROM raw.federal_contracts LEFT JOIN names USING (vendor_name)
    WHERE contract_date >= (SELECT min(award_date) - $days FROM central)
), found AS (
    SELECT contract_number FROM central WHERE whole_number IN (SELECT number FROM numbers) OR ($short_numbers AND short_number IN (SELECT number FROM numbers))
    UNION
    -- Values less than a dollar apart have the same whole dollars, or one more or less.
    SELECT contract_number FROM (SELECT *, floor(value) + unnest([-1, 0, 1]) AS dollars FROM central) c
    JOIN disclosed d ON d.contract_date = c.award_date AND floor(d.value) = c.dollars AND abs(d.value - c.value) < 1
    UNION
    -- Days at most $days apart are in the same span of $days or the next one, which spares comparing
    -- all the contracts a vendor ever had with each other.
    SELECT contract_number FROM (SELECT *, (award_date - DATE '2000-01-01') // $days + unnest([-1, 0, 1]) AS span FROM central) c
    JOIN disclosed d ON d.vendor = c.vendor AND d.vendor <> '' AND d.span = c.span
        AND abs(d.contract_date - c.award_date) <= $days AND abs(d.value - c.value) <= $tolerance * c.value
)
SELECT count(*) AS contracts, count(*) FILTER (contract_number IN (SELECT contract_number FROM found)) AS found FROM central;
