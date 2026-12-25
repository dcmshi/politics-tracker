-- Ontario's highway contracts in the newest program, by kind of work, status and range of cost.
-- Ranges are not added up. cost_high is NULL for "over $1 billion".
SELECT work, status, cost_low, cost_high, count(*) AS contracts, max(published) AS published
FROM raw.ontario_highway_program
WHERE published = (SELECT max(published) FROM raw.ontario_highway_program)
GROUP BY work, status, cost_low, cost_high ORDER BY work, status, cost_low;
