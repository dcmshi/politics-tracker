-- Contacts with each elected member and with their staff, in one year and in the year before. Those whose
-- member is not known are left out: they are in the total of lobbying_contacts_by_kind.sql.
SELECT member_name, any_value(institution) AS institution,
    count(*) FILTER (year(contact_date) = $year) AS contacts,
    count(*) FILTER (year(contact_date) = $year AND official_kind = 'member') AS in_person,
    count(*) FILTER (year(contact_date) = $year - 1) AS before
FROM core.lobbying_communications
WHERE level = $level AND official_kind IN ('member', 'member_staff') AND member_name IS NOT NULL
    AND year(contact_date) IN ($year, $year - 1)
GROUP BY member_name HAVING contacts > 0 ORDER BY contacts DESC, member_name;
