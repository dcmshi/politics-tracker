-- City Council votes per term: unanimous, lopsided (under a quarter of ballots lost) or divided.
WITH counted AS (
    SELECT v.session, v.vote_id, count(*) FILTER (b.ballot = 'yes') AS yes, count(*) FILTER (b.ballot = 'no') AS no
    FROM core.vote_ballots b JOIN votes v ON v.vote_id = b.vote_id AND v.level = 'toronto'
    WHERE b.level = 'toronto' AND v.body = 'City Council'
    GROUP BY ALL HAVING count(*) FILTER (b.ballot IN ('yes', 'no')) > 0
)
SELECT session, count(*) AS votes,
    count(*) FILTER (least(yes, no) = 0) AS unanimous,
    count(*) FILTER (least(yes, no) > 0 AND least(yes, no) / (yes + no) < 0.25) AS lopsided,
    count(*) FILTER (least(yes, no) / (yes + no) >= 0.25) AS divided
FROM counted GROUP BY session ORDER BY session;
