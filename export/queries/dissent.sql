-- Per vote, members who voted against most of their own party. Only parties with at least
-- three members voting count, because two members can only agree or tie.
WITH counted AS (
    SELECT *, least(yes, no) AS against, yes + no AS ballots
    FROM party_sides WHERE yes <> no AND yes + no >= 3
), per_vote AS (
    SELECT level, parliament, vote_id, sum(against) AS dissenters, sum(ballots) AS party_ballots,
        list({'party': party, 'n': against} ORDER BY against DESC, party) FILTER (against > 0) AS parties
    FROM counted GROUP BY ALL
)
SELECT p.*, v.session, v.vote_date, v.subject, v.bill_number,
    sum(dissenters) OVER (PARTITION BY p.level, p.parliament) AS all_dissenters,
    sum(party_ballots) OVER (PARTITION BY p.level, p.parliament) AS all_ballots,
    count(*) FILTER (dissenters > 0) OVER (PARTITION BY p.level, p.parliament) AS votes_with_dissent
FROM per_vote p JOIN votes v ON v.level = p.level AND v.vote_id = p.vote_id
QUALIFY dissenters > 0
    AND row_number() OVER (PARTITION BY p.level, p.parliament ORDER BY dissenters DESC, v.vote_date DESC NULLS LAST, p.vote_id) <= $keep
ORDER BY p.level, p.parliament DESC, dissenters DESC, v.vote_date DESC NULLS LAST, p.vote_id;
