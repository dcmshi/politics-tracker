-- Federal contracts signed in the window, by size of their current value: band 0 is below the
-- first of $edges, the last band at or above the last. Records with no positive value
-- (mostly standing offers and cancellations) belong to no band.
SELECT len(list_filter($edges::DOUBLE[], lambda edge: value >= edge)) AS band,
    count(*) AS contracts, sum(value) AS value,
    coalesce(sum(value) FILTER (procurement_method = 'non_competitive'), 0) AS non_competitive_value,
    coalesce(sum(value) FILTER (procurement_method = 'advance_notice'), 0) AS advance_notice_value
FROM contracts
WHERE level = 'federal' AND value > 0 AND year_start BETWEEN $first AND $last
GROUP BY band ORDER BY band;
