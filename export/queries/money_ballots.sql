-- How each member voted on money measures, with the party and district printed that day.
SELECT b.vote_id, b.person_name, b.party, b.district, b.ballot
FROM core.money_votes m JOIN core.vote_ballots b USING (level, vote_id)
WHERE m.level = $level AND b.person_name IS NOT NULL ORDER BY b.person_name, b.vote_id, b.party, b.ballot;
