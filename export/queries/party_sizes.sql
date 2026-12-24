-- Ballots cast by each party and votes held, per Parliament: sets the order of the grid.
SELECT level, parliament, party, sum(yes + no) AS ballots,
    (SELECT count(DISTINCT s.vote_id) FROM party_sides s
     WHERE s.level = p.level AND s.parliament = p.parliament) AS votes
FROM party_sides p GROUP BY ALL ORDER BY level, parliament DESC, ballots DESC, party;
