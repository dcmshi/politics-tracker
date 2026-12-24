-- For each pair of parties and each Parliament, the votes where both had a majority side
-- and how often those sides matched. A party split evenly has no side in that vote. Both
-- orders of each pair are returned.
SELECT a.level, a.parliament, a.party AS a, b.party AS b, count(*) AS votes,
    count(*) FILTER ((a.yes > a.no) = (b.yes > b.no)) AS same
FROM party_sides a JOIN party_sides b
    ON b.level = a.level AND b.vote_id = a.vote_id AND b.party <> a.party
WHERE a.yes <> a.no AND b.yes <> b.no
GROUP BY ALL ORDER BY a.level, a.parliament DESC, a.party, b.party;
