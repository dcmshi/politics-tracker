-- Votes for the table: the newest 400 per government plus up to 100 older spending votes,
-- whole-chamber votes only (Toronto's committees stay in the total).
WITH ranked AS (
    SELECT *, row_number() OVER (PARTITION BY level ORDER BY vote_date DESC NULLS LAST, vote_id DESC) AS newest,
        row_number() OVER (PARTITION BY level, is_spending ORDER BY vote_date DESC NULLS LAST, vote_id DESC) AS newest_kind
    FROM votes WHERE (body IN ('House of Commons', 'City Council') OR level = 'ontario') AND vote_date IS NOT NULL
)
SELECT level, vote_id, vote_date, vote_date_end, body, left(subject, 220) AS subject, bill_number, result, yeas, nays,
    is_spending, agenda_item, (SELECT count(*) FROM votes) AS total_rows
FROM ranked WHERE newest <= 400 OR (is_spending AND newest_kind <= 100)
ORDER BY vote_date DESC, level, vote_id DESC LIMIT 1500;
