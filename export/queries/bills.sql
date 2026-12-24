-- Bills of the two newest sessions of each legislature, plus government bills that became
-- law in older ones. outcome explains the published status: a bill that was still "at
-- second reading" when its session ended went no further.
WITH newest AS (
    SELECT level, session, row_number() OVER (PARTITION BY level ORDER BY session DESC) AS age
    FROM (SELECT DISTINCT level, session FROM core.bills)
), sorted AS (
    SELECT b.*, n.age,
        CASE WHEN regexp_matches(status, 'royal assent', 'i') THEN 'became_law'
             WHEN regexp_matches(status, 'defeated|lost|ruled out|not proceeded', 'i') THEN 'rejected'
             WHEN n.age = 1 THEN 'in_progress' ELSE 'ended_with_session' END AS outcome
    FROM core.bills b JOIN newest n USING (level, session)
)
SELECT level, session, number, left(title, 200) AS title, bill_type, sponsor, status, outcome, introduced_date, latest_date,
    (SELECT count(*) FROM core.bills) AS total_rows
FROM sorted
WHERE age <= 2 OR (outcome = 'became_law' AND bill_type ILIKE '%government%')
ORDER BY latest_date DESC NULLS LAST, level, session DESC, number LIMIT 1500;
