-- Every recorded vote on a money measure, oldest first within its item. A likely date only helps to sort.
SELECT m.item_id, m.stage, m.decides, v.vote_id, v.vote_date, v.vote_date_end, v.likely_date, v.likely_date_end, left(v.subject, 300) AS subject, v.result, v.yeas, v.nays
FROM core.money_votes m JOIN dated_votes v USING (level, vote_id)
WHERE m.level = $level ORDER BY v.session, coalesce(v.vote_date, v.likely_date) NULLS FIRST, len(v.vote_id), v.vote_id;
