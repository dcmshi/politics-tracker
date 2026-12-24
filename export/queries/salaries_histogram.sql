-- People on the Ontario salary disclosure per year and pay band of $width dollars above
-- $floor. Band $last holds everyone above it too. No names, employers or titles.
SELECT year, least($last, floor((salary - $floor) / $width))::INTEGER AS band, count(*) AS people
FROM core.public_salaries WHERE salary >= $floor
GROUP BY ALL ORDER BY year, band;
