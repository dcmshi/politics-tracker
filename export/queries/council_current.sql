-- Members of the newest council term, from its City Council ballots.
SELECT DISTINCT person_name FROM core.vote_ballots b JOIN votes v USING (level, vote_id)
WHERE level = 'toronto' AND body = 'City Council'
  AND session = (SELECT max(session) FROM votes WHERE level = 'toronto' AND body = 'City Council')
ORDER BY person_name;
