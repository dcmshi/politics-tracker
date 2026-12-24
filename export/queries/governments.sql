-- Governments of the day, oldest first.
SELECT level, start_date, end_date, leader, leader_title, party, term, is_majority, note, source_url
FROM core.governments ORDER BY level, start_date;
