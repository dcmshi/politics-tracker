-- Clients and organizations with a contact in the newest two years or a registration that is active. One name spelled
-- in several ways is one client, under the spelling used most. The register says of an organization with lobbyists on its
-- own staff what kind it is, and that also tells of a client with the same name that it is no private person. A name that
-- holds a lobbyist's own is marked, so that the site does not name the lobbyist.
WITH clients AS (
    SELECT registration_id, client, vendor_key(client) AS client_key, status = 'active' AS is_active,
        coalesce(bool_or(client_kind IN ('corporation', 'association', 'non_profit')) OVER (PARTITION BY vendor_key(client)), false)
            AS is_organization, client_kind IS NOT DISTINCT FROM 'own_name' AS is_own_name
    FROM core.lobbying_registrations WHERE level = $level AND client IS NOT NULL
), contacts AS (
    SELECT registration_id, count(*) FILTER (year(contact_date) = $year) AS now,
        count(*) FILTER (year(contact_date) = $year - 1) AS before
    FROM core.lobbying_communications WHERE level = $level GROUP BY registration_id
)
SELECT mode(client ORDER BY client) AS client, bool_or(is_organization) AS is_organization, bool_or(is_own_name) AS is_own_name,
    coalesce(sum(now), 0)::BIGINT AS contacts, coalesce(sum(before), 0)::BIGINT AS before,
    count(*) FILTER (is_active) AS registrations
FROM clients LEFT JOIN contacts USING (registration_id)
GROUP BY client_key HAVING contacts > 0 OR before > 0 OR registrations > 0
ORDER BY contacts DESC, registrations DESC, client;
