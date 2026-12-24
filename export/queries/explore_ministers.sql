SELECT organization_id, person_name, party, title, link, start_date, end_date FROM core.organization_ministers
WHERE level = $level ORDER BY organization_id, start_date, person_name, title;
