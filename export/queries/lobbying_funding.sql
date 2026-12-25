-- Active registrations whose client says it got money from a government, by whose money it is. One client can name
-- several, so the rows are not added up. The register asks for no amounts.
SELECT f.funder, count(DISTINCT f.registration_id) AS registrations, count(DISTINCT r.client) AS clients
FROM core.lobbying_funding f JOIN core.lobbying_registrations r USING (level, source, registration_id)
WHERE f.level = $level AND r.status = 'active' GROUP BY f.funder ORDER BY registrations DESC, f.funder;
