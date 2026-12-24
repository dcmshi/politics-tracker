-- TEMP TABLE party_sides: yes and no ballots per party and vote in the House of Commons and
-- Ontario's legislature. Independents are not a party and are left out. A session such as
-- '45-1' is Parliament 45. Needs the votes table (setup_votes.sql).
CREATE OR REPLACE TEMP TABLE party_sides AS
SELECT v.level, split_part(v.session, '-', 1)::INTEGER AS parliament, v.vote_id, b.party,
    count(*) FILTER (b.ballot = 'yes') AS yes, count(*) FILTER (b.ballot = 'no') AS no
FROM core.vote_ballots b JOIN votes v ON v.vote_id = b.vote_id AND v.level = b.level
WHERE b.level IN ('federal', 'ontario') AND b.party IS NOT NULL AND b.party <> 'Independent'
  AND regexp_matches(v.session, '^\d+-\d+$') AND b.ballot IN ('yes', 'no')
GROUP BY ALL;
