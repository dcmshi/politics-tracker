-- Every name in the lists of vendors of the two governments that publish their contracts, and of the suppliers Ontario
-- paid. export/private.py takes a name that is one of these for an organization's, unless it reads like a person's.
-- is_company: the name ends in a legal form, so its words are those of companies. Lists of vendors also hold people.
WITH vendors AS (
    SELECT vendor AS name FROM core.contracts WHERE vendor IS NOT NULL
    UNION
    SELECT payee FROM core.payments WHERE source = 'ontario.payments' AND payment_type = 'vendor' AND payee IS NOT NULL
)
SELECT name, regexp_matches(name, '\b(inc|incorporated|ltd|limited|lt[ée]e|limit[ée]e|corp|corporation|llp|ulc)\b', 'i') AS is_company
FROM vendors ORDER BY name;
