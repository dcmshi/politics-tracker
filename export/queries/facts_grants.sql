-- Federal grants that repeat another in everything a reader would compare, under another id.
SELECT coalesce(sum(copies - 1), 0)::BIGINT AS repeats, coalesce(sum(value * (copies - 1)), 0) AS value FROM (
    SELECT value, count(*) AS copies FROM core.grants WHERE level = 'federal'
    GROUP BY organization, program, recipient, agreement_date, end_date, value, description HAVING count(*) > 1
);
