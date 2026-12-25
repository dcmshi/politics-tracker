-- Contributions to one government's parties by year. Money a party hands on to a contestant is left out.
-- The newest year of federal parties comes from quarterly returns and is not complete (is_interim).
SELECT level, party, year, sum(amount) AS amount,
    sum(amount) FILTER (donor_class = 'small_total') AS small_total,
    count(*) FILTER (donor_class <> 'small_total') AS listed, bool_or(return_status = 'interim') AS is_interim,
    count(*) AS entries, max(period_end) AS last_day
FROM core.donations
WHERE recipient_type = 'party' AND NOT counted_elsewhere AND level = $level
GROUP BY ALL ORDER BY year, amount DESC, party;
