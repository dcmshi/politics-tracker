-- Federal contracts signed since April 2017 with a value at award: total then and now.
SELECT sum(original_value) AS at_award, sum(value) AS now, count(*) AS contracts,
    count(*) FILTER (value > original_value) AS grew
FROM contracts
WHERE level = 'federal' AND year_start BETWEEN DATE '2017-04-01' AND $last AND original_value > 0;
