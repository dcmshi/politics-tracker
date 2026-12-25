-- Contacts of one year by what the registration is about. A registration can have up to three subjects, so a contact
-- can count under each of them, but only once in a group of subjects ({groups}).
SELECT {groups} AS subject, count(DISTINCT c.communication_id) AS contacts, count(DISTINCT c.registration_id) AS registrations
FROM core.lobbying_communications c JOIN core.lobbying_subjects s USING (level, source, registration_id)
WHERE c.level = $level AND year(c.contact_date) = $year
GROUP BY ALL ORDER BY contacts DESC, 1;
