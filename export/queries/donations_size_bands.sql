-- Contributions listed one by one, by size and party in one year. A donor who gave several times is in
-- the band of each contribution, not of the total. Bands with fewer than $fewest contributions have
-- no figures, so that no single person's gift can be read from them.
WITH banded AS (
    SELECT party, amount, CASE WHEN amount <= 200 THEN 1 WHEN amount <= 500 THEN 2 WHEN amount <= 1000 THEN 3 ELSE 4 END AS band
    FROM core.donations
    WHERE level = $level AND year = $year AND recipient_type = 'party' AND NOT counted_elsewhere
      AND donor_class <> 'small_total' AND amount > 0
)
SELECT party, band, count(*) < $fewest AS is_hidden,
    CASE WHEN count(*) >= $fewest THEN count(*) END AS contributions,
    CASE WHEN count(*) >= $fewest THEN sum(amount) END AS amount
FROM banded GROUP BY party, band ORDER BY party, band;
