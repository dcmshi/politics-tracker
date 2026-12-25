-- How each member voted on money measures, with the party and district printed that day.
-- A name printed with and without its accents ("Leitão", "Leitao") is one member.
SELECT b.vote_id, max(b.person_name) OVER (PARTITION BY lower(strip_accents(b.person_name))) AS person_name,
    b.party, b.district, b.ballot
FROM core.money_votes m JOIN core.vote_ballots b USING (level, vote_id)
WHERE m.level = $level AND b.person_name IS NOT NULL ORDER BY person_name, b.vote_id, b.party, b.ballot;
