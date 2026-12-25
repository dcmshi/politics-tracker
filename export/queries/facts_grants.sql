-- Smaller federal grants, or ones without a start date, that repeat another in everything a reader would
-- compare, under another id. The larger ones are in possible_duplicates, which asks for less.
SELECT coalesce(sum(copies - 1), 0)::BIGINT AS repeats, coalesce(sum(value * (copies - 1)), 0) AS value FROM (
    SELECT value, count(*) AS copies FROM core.grants
    WHERE level = 'federal' AND recipient IS NOT NULL
      AND grant_id NOT IN (SELECT reference FROM possible_duplicates WHERE kind = 'grants')
    GROUP BY organization, program, recipient, agreement_date, end_date, value, description HAVING count(*) > 1
);
