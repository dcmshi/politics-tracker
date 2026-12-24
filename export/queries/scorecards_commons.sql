-- One row per MP and session, from the votes whose individual ballots are loaded.
-- * eligible: votes held between the MP's first and last ballot in the session, or to its
--   end if they voted in the last 60 days. The House lists nobody as absent, so a missed
--   vote is one with no yes/no ballot. Paired MPs (who agree with an opponent that neither
--   will vote) count as not voting.
-- * with_party: the MP's yes/no votes on the side most of their party took, using the
--   party they belonged to at the time. Ties, independents and parties with a single
--   voter are left out. Private members' bills are often free votes.
WITH ballots AS (
    SELECT v.session, v.vote_id, v.vote_date, v.is_spending, b.person_name, b.party, b.ballot
    FROM core.vote_ballots b JOIN votes v ON v.vote_id = b.vote_id AND v.level = 'federal'
    WHERE b.level = 'federal'
), held AS (
    SELECT DISTINCT session, vote_id, vote_date FROM ballots
), ends AS (
    SELECT session, max(vote_date) AS last_held FROM held GROUP BY session
), spans AS (
    SELECT session, person_name, min(vote_date) AS first_vote,
        CASE WHEN max(vote_date) >= any_value(last_held) - INTERVAL 60 DAY
             THEN any_value(last_held) ELSE max(vote_date) END AS last_vote
    FROM ballots JOIN ends USING (session) GROUP BY ALL
), eligible AS (
    SELECT s.session, s.person_name, count(*) AS eligible
    FROM spans s JOIN held h ON h.session = s.session AND h.vote_date BETWEEN s.first_vote AND s.last_vote
    GROUP BY ALL
), sides AS (
    SELECT vote_id, party, count(*) FILTER (ballot = 'yes') AS yes, count(*) FILTER (ballot = 'no') AS no
    FROM ballots WHERE party <> 'Independent' GROUP BY ALL
)
SELECT b.session, b.person_name, arg_max(b.party, b.vote_date) AS party,
    any_value(e.eligible) AS eligible,
    count(*) FILTER (ballot IN ('yes', 'no')) AS cast_votes,
    count(*) FILTER (ballot IN ('yes', 'no') AND s.yes <> s.no AND s.yes + s.no > 1) AS party_votes,
    count(*) FILTER (ballot IN ('yes', 'no') AND s.yes <> s.no AND s.yes + s.no > 1
                     AND (ballot = 'yes') = (s.yes > s.no)) AS with_party,
    count(*) FILTER (is_spending AND ballot = 'yes') AS spending_yes,
    count(*) FILTER (is_spending AND ballot = 'no') AS spending_no
FROM ballots b JOIN eligible e USING (session, person_name) LEFT JOIN sides s USING (vote_id, party)
GROUP BY b.session, b.person_name ORDER BY b.session DESC, b.person_name;
