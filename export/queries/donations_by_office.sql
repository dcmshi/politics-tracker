-- Contributions to candidates in one municipal election by the office they ran for, with the part that the candidates
-- and their spouses gave themselves.
SELECT office, recipient_type, count(DISTINCT recipient) AS recipients, count(*) AS entries, sum(amount) AS amount,
    coalesce(sum(amount) FILTER (donor_class = 'candidate'), 0) AS own_amount,
    count(*) FILTER (donor_class = 'candidate') AS own_entries, coalesce(sum(returned), 0) AS returned
FROM core.donations WHERE level = $level AND year = $year AND office IS NOT NULL
GROUP BY ALL ORDER BY amount DESC, office;
