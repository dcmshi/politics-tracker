-- Contacts of one year and of the year before by the office contacted. No office: one that ingest could not place.
SELECT institution, count(*) FILTER (year(contact_date) = $year) AS contacts,
    count(*) FILTER (year(contact_date) = $year - 1) AS before,
    count(DISTINCT registration_id) FILTER (year(contact_date) = $year) AS registrations
FROM core.lobbying_communications WHERE level = $level AND year(contact_date) IN ($year, $year - 1)
GROUP BY institution HAVING contacts > 0 ORDER BY contacts DESC, institution;
