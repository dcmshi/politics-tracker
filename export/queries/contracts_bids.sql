-- Federal contracts awarded competitively, by number of bids received. Zero and blank are
-- not credible for a competition, so both count as "not stated".
SELECT CASE WHEN coalesce(number_of_bids, 0) <= 0 THEN 'Number not stated'
            WHEN number_of_bids = 1 THEN 'One bid'
            WHEN number_of_bids = 2 THEN 'Two bids'
            WHEN number_of_bids = 3 THEN 'Three bids'
            ELSE 'Four or more bids' END AS label,
    count(*) AS contracts, sum(value) AS value
FROM contracts
WHERE level = 'federal' AND procurement_method = 'competitive' AND year_start BETWEEN $first AND $last
GROUP BY label ORDER BY contracts DESC, label;
