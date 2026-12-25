-- Clients and organizations with the most active registrations.
SELECT level, client, count(*) AS registrations,
    count(*) FILTER (lobbyist_type = 'consultant') AS by_consultants, max(changed_date) AS newest_change
FROM core.lobbying_registrations WHERE status = 'active' AND client IS NOT NULL AND level = $level
GROUP BY ALL ORDER BY registrations DESC, client LIMIT $rows;
