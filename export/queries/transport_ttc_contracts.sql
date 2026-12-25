-- City contracts whose description names the TTC. The TTC buys for itself and is on neither of the City's
-- lists; these are what City divisions bought that touches it, such as roadwork around streetcar tracks.
SELECT contract_date, organization, vendor, trim(regexp_replace(description, '\s+', ' ', 'g')) AS description, value, procurement_method
FROM core.contracts
WHERE level = 'toronto' AND regexp_matches(description, '\bTTC\b|Toronto Transit', 'i')
ORDER BY contract_date DESC NULLS LAST, value DESC, vendor;
