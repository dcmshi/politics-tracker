-- How many active registrations are about each subject. One registration can have many subjects.
SELECT s.level, s.subject, count(DISTINCT s.registration_id) AS registrations
FROM core.lobbying_subjects s JOIN core.lobbying_registrations r USING (level, source, registration_id)
WHERE r.status = 'active' AND s.level = $level GROUP BY ALL ORDER BY registrations DESC, subject;
