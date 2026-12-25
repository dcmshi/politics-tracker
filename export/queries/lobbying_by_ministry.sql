-- How many active registrations name each ministry as one they mean to lobby. A registration often
-- names many, so these are not added up, and they are not meetings.
SELECT t.level, coalesce(o.name, t.target) AS ministry, o.organization_id,
    count(DISTINCT t.registration_id) AS registrations, count(DISTINCT r.client) AS clients
FROM core.lobbying_targets t JOIN core.lobbying_registrations r USING (level, source, registration_id)
LEFT JOIN core.organization_names n ON n.level = t.level AND n.published_name = t.target
LEFT JOIN core.organizations o ON o.level = n.level AND o.organization_id = n.organization_id
WHERE t.target_type = 'ministry' AND r.status = 'active' AND t.level = $level
GROUP BY ALL ORDER BY registrations DESC, ministry;
