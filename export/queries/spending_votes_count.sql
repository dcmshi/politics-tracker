-- House of Commons spending votes and all votes per session.
SELECT session, count(*) AS votes, count(*) FILTER (is_spending) AS spending_votes,
    count(*) FILTER (vote_id IN (SELECT vote_id FROM core.vote_ballots WHERE level = 'federal')) AS with_ballots,
    max(vote_date) AS last_vote
FROM votes WHERE level = 'federal' GROUP BY session ORDER BY session DESC;
