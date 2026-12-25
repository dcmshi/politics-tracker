-- Contacts with public office-holders by year and by who was contacted. One contact is one office-holder on one
-- day about one registration; ``reports`` counts each lobbyist who reported it, as the registrar does.
SELECT year(contact_date) AS year, official_kind, count(*) AS contacts, sum(reports) AS reports
FROM core.lobbying_communications WHERE level = $level AND contact_date IS NOT NULL
GROUP BY ALL ORDER BY year, official_kind;
