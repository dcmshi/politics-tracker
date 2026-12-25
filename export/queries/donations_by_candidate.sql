-- Contributions to each candidate in one municipal election. ``entries`` says which ones rest on too few to be shown.
SELECT office, recipient, district, count(*) AS entries, sum(amount) AS amount
FROM core.donations WHERE level = $level AND year = $year AND recipient_type = 'candidate' AND office IS NOT NULL
GROUP BY ALL ORDER BY amount DESC, recipient;
