-- Federal grants whose program the publisher left blank: those whose program was read from the description (is_read), and
-- those that name none. {scope} says which grants are meant. Needs setup_named.sql.
SELECT program IS NOT NULL AS is_read, count(*) AS grants, coalesce(sum(value), 0) AS value
FROM named_grants WHERE level = 'federal' AND (program IS NULL OR program_from = 'description') AND {scope}
GROUP BY ALL ORDER BY is_read DESC;
