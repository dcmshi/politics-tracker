-- Ontario registrations, and those read in full (the list alone does not say when one began).
SELECT count(*) AS registrations, count(start_date) AS in_full
FROM core.lobbying_registrations WHERE source = 'lobbying.ontario';
