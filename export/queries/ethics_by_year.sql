-- Declarations and orders in the federal ethics registry by kind and year of publication.
-- It has not been checked whether the registry still holds every declaration of its early years.
SELECT kind, rules, year(disclosed_date) AS year, count(*) AS declarations, sum(value) AS penalties
FROM core.ethics_disclosures WHERE disclosed_date IS NOT NULL GROUP BY ALL ORDER BY year, kind, rules;
