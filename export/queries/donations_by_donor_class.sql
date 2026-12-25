-- What kind of donor gave to federal parties, by year. Businesses and unions could give until the
-- rules changed in 2004 and 2007.
SELECT year, donor_class, sum(amount) AS amount, count(*) AS entries
FROM core.donations
WHERE level = 'federal' AND recipient_type = 'party' AND NOT counted_elsewhere
GROUP BY ALL ORDER BY year, donor_class;
