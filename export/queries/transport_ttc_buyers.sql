-- How many City bodies are on the City's contract lists, and how many contracts of the TTC itself.
SELECT count(DISTINCT organization) AS organizations,
    count(*) FILTER (organization ILIKE $organization) AS own_contracts
FROM core.contracts WHERE level = 'toronto';
