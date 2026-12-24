-- Spending votes, all votes and votes with individual ballots, per session.
SELECT level, session, count(*) AS votes, count(*) FILTER (is_spending) AS spending_votes,
    count(*) FILTER (vote_id IN (SELECT b.vote_id FROM core.vote_ballots b WHERE b.level = votes.level)) AS with_ballots,
    max(vote_date) AS last_vote
FROM votes WHERE level IN ('federal', 'ontario') GROUP BY level, session ORDER BY level, session DESC;
