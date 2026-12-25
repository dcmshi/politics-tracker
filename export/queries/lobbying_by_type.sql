-- Active registrations by who lobbies.
SELECT lobbyist_type, count(*) AS registrations, count(DISTINCT client) AS clients, max(changed_date) AS newest_change
FROM core.lobbying_registrations WHERE level = $level AND status = 'active'
GROUP BY ALL ORDER BY registrations DESC, lobbyist_type;
