-- One row per member and council term, City Council votes only. Most votes before
-- November 2022 have no date, so the term is the finest reliable grouping.
-- * eligible: votes where the member is listed as yes, no or absent. A declared conflict
--   of interest ('other') is not counted as a missed vote.
-- * with_majority: yes/no votes on the side most of council took; ties are left out.
WITH ballots AS (
    SELECT v.session, v.vote_id, v.is_spending, b.person_name, b.ballot,
        count(*) FILTER (b.ballot = 'yes') OVER (PARTITION BY v.vote_id) AS yes,
        count(*) FILTER (b.ballot = 'no') OVER (PARTITION BY v.vote_id) AS no
    FROM core.vote_ballots b JOIN votes v ON v.vote_id = b.vote_id AND v.level = 'toronto'
    WHERE b.level = 'toronto' AND v.body = 'City Council'
)
SELECT session, person_name, count(*) FILTER (ballot <> 'other') AS eligible,
    count(*) FILTER (ballot IN ('yes', 'no')) AS cast_votes,
    count(*) FILTER (ballot IN ('yes', 'no') AND yes <> no) AS decided_votes,
    count(*) FILTER (ballot IN ('yes', 'no') AND yes <> no AND (ballot = 'yes') = (yes > no)) AS with_majority,
    count(*) FILTER (is_spending AND ballot = 'yes') AS spending_yes,
    count(*) FILTER (is_spending AND ballot = 'no') AS spending_no
FROM ballots GROUP BY ALL ORDER BY session DESC, person_name;
