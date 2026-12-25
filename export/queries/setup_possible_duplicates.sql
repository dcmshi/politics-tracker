-- TEMP TABLE possible_duplicates: grants and contracts that may be one agreement listed twice.
-- Nothing in the files proves it, so nothing is left out of any total: this only marks them.
--
-- One row per marked record. Those that share a government, an organization, a name (see
-- setup_vendor_key.sql), a day and an amount of {least} or more, under different references, are a
-- group. group_id is the first of their references in the alphabet; other_reference is that one too, or
-- the second for the first itself.
-- * Grants: the start date and the value. Toronto's have no reference, so only federal ones can be told apart.
-- * Contracts: the day of signing and the value at award, or the value now where that is not published. Two
--   reports of one contract often differ in the value now, because only one was amended later.
-- A name that is not stated is nobody's, so it is never the same as another.
CREATE OR REPLACE TEMP TABLE possible_duplicates AS
WITH records AS (
    SELECT 'grants' AS kind, level, grant_id AS reference, organization, recipient AS name, vendor_key(recipient) AS name_key,
        agreement_date AS day, value AS agreed, value
    FROM named_grants WHERE value >= {least} AND recipient IS NOT NULL
    UNION ALL
    SELECT 'contracts', level, contract_id, organization, vendor_name, vendor_key, contract_date, coalesce(original_value, value), value
    FROM contracts WHERE coalesce(original_value, value) >= {least}
)
SELECT *, min(reference) OVER same AS group_id,
    list_filter(list_sort(list(reference) OVER same), lambda other: other <> reference)[1] AS other_reference
FROM records WHERE reference IS NOT NULL AND day IS NOT NULL AND name_key <> ''
WINDOW same AS (PARTITION BY kind, level, organization, name_key, day, agreed)
QUALIFY min(reference) OVER same <> max(reference) OVER same;
