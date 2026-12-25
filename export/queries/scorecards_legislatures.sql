-- One row per member and session of the House of Commons and Ontario's Legislative
-- Assembly, from the votes whose individual ballots are loaded.
-- * eligible: votes held between the member's first and last ballot in the session, or to
--   its end if they voted in the last 60 days. The House lists nobody as absent, so a
--   missed vote is one with no yes/no ballot. Paired members (who agree with an opponent
--   that neither will vote) count as not voting.
-- * with_party: the member's yes/no votes on the side most of their party took, using the
--   party they belonged to at the time. Left out: independents (they have no caucus), ties,
--   and votes where fewer than three party members took part, because two members can only
--   agree or tie, which would always give 100%. Private members' bills are often free votes.
-- * with_majority: yes/no votes on the side that won; shown for Ontario only.
-- A name printed with and without its accents ("Leitão", "Leitao") is one member.
-- Ballots of nobody in particular ("Acting Speaker", a misspelled name) have no party. They count
-- for their vote and get no row of their own.
WITH ballots AS (
    SELECT v.level, v.session, v.vote_id, v.vote_date, v.is_spending, b.party, b.ballot,
        max(b.person_name) OVER (PARTITION BY v.level, lower(strip_accents(b.person_name))) AS person_name
    FROM core.vote_ballots b JOIN votes v ON v.vote_id = b.vote_id AND v.level = b.level
    WHERE b.level IN ('federal', 'ontario') AND v.vote_date IS NOT NULL
), held AS (
    SELECT DISTINCT level, session, vote_id, vote_date FROM ballots
), ends AS (
    SELECT level, session, max(vote_date) AS last_held FROM held GROUP BY level, session
), spans AS (
    SELECT level, session, person_name, min(vote_date) AS first_vote,
        CASE WHEN max(vote_date) >= any_value(last_held) - INTERVAL 60 DAY
             THEN any_value(last_held) ELSE max(vote_date) END AS last_vote
    FROM ballots JOIN ends USING (level, session) GROUP BY level, session, person_name
), eligible AS (
    SELECT s.level, s.session, s.person_name, count(*) AS eligible
    FROM spans s JOIN held h ON h.level = s.level AND h.session = s.session
        AND h.vote_date BETWEEN s.first_vote AND s.last_vote
    GROUP BY s.level, s.session, s.person_name
), chamber AS (
    SELECT level, vote_id, count(*) FILTER (ballot = 'yes') AS all_yes, count(*) FILTER (ballot = 'no') AS all_no
    FROM ballots GROUP BY level, vote_id
), sides AS (
    SELECT level, vote_id, party, count(*) FILTER (ballot = 'yes') AS yes, count(*) FILTER (ballot = 'no') AS no
    FROM ballots WHERE party <> 'Independent' GROUP BY level, vote_id, party
)
SELECT b.level, b.session, b.person_name, arg_max(b.party, (b.vote_date, b.vote_id, b.party)) AS party,
    any_value(e.eligible) AS eligible,
    count(*) FILTER (ballot IN ('yes', 'no')) AS cast_votes,
    count(*) FILTER (ballot IN ('yes', 'no') AND s.yes <> s.no AND s.yes + s.no >= 3) AS party_votes,
    count(*) FILTER (ballot IN ('yes', 'no') AND s.yes <> s.no AND s.yes + s.no >= 3
                     AND (ballot = 'yes') = (s.yes > s.no)) AS with_party,
    count(*) FILTER (ballot IN ('yes', 'no') AND all_yes <> all_no) AS decided_votes,
    count(*) FILTER (ballot IN ('yes', 'no') AND all_yes <> all_no AND (ballot = 'yes') = (all_yes > all_no)) AS with_majority,
    count(*) FILTER (is_spending AND ballot = 'yes') AS spending_yes,
    count(*) FILTER (is_spending AND ballot = 'no') AS spending_no
FROM ballots b JOIN eligible e USING (level, session, person_name)
JOIN chamber c USING (level, vote_id) LEFT JOIN sides s USING (level, vote_id, party)
GROUP BY b.level, b.session, b.person_name HAVING bool_or(b.party IS NOT NULL)
ORDER BY b.level, b.session DESC, b.person_name;
