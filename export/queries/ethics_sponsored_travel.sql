-- Trips of MPs paid for by someone else, newest first. No cost is published in the registry.
SELECT person_name AS name, counterpart AS sponsor, place, description AS purpose, start_date, end_date, disclosed_date
FROM core.ethics_disclosures WHERE kind = 'sponsored_travel' ORDER BY start_date DESC, name, sponsor;
