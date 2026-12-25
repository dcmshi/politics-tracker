-- Words that are names of people: how many people on Ontario's salary list have each as a first name, and as a last
-- name. Only used to recognize a person's name (export/private.py): none of these names leaves the database.
WITH people AS (SELECT DISTINCT first_name, last_name FROM core.public_salaries),
words AS (
    SELECT unnest(string_split_regex(trim(regexp_replace(upper(strip_accents(first_name)), '[^A-Z]+', ' ', 'g')), ' +')) AS word, 1 AS first, 0 AS last FROM people
    UNION ALL
    SELECT unnest(string_split_regex(trim(regexp_replace(upper(strip_accents(last_name)), '[^A-Z]+', ' ', 'g')), ' +')), 0, 1 FROM people
)
SELECT word, sum(first)::BIGINT AS as_first, sum(last)::BIGINT AS as_last FROM words WHERE word <> '' GROUP BY word
ORDER BY word;
