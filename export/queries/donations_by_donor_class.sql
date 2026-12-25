-- What kind of donor gave to federal parties, riding associations, candidates and contestants, by year.
-- Businesses and unions could give to parties until the rules changed in 2004, and to the others until 2007.
SELECT recipient_type, year, donor_class, sum(amount) AS amount, count(*) AS entries
FROM core.donations
WHERE level = 'federal' AND list_contains($recipients, recipient_type) AND NOT counted_elsewhere
GROUP BY ALL ORDER BY recipient_type, year, donor_class;
