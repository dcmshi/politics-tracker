-- Every recorded vote on a money measure, oldest first within its item.
SELECT m.item_id, m.stage, m.decides, v.vote_id, v.vote_date, left(v.subject, 300) AS subject, v.result, v.yeas, v.nays
FROM core.money_votes m JOIN core.votes v USING (level, vote_id)
WHERE m.level = $level ORDER BY v.session, v.vote_date NULLS FIRST, len(v.vote_id), v.vote_id;
