-- Who held each federal riding, from the 42nd Parliament on.
SELECT district_key, district, province, person_id, person_name, party, start_date, end_date FROM core.member_terms
WHERE level = 'federal' AND (end_date IS NULL OR end_date >= DATE '2015-10-19') ORDER BY district_key, start_date, person_id;
