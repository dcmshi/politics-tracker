-- Contributions to the candidates in one municipal election by office and by size. A donor who gave several times is in the
-- band of each contribution. What candidates and their spouses gave has no limit like the others', so it is left out.
SELECT office, CASE WHEN amount <= 200 THEN 1 WHEN amount <= 500 THEN 2 WHEN amount <= 1000 THEN 3 ELSE 4 END AS band,
    count(*) AS entries, sum(amount) AS amount
FROM core.donations
WHERE level = $level AND year = $year AND recipient_type = 'candidate' AND office IS NOT NULL AND donor_class <> 'candidate'
    AND amount > 0
GROUP BY ALL ORDER BY office, band;
