-- Declarations by kind and year of publication: those of MPs and ministers, how many of them are the
-- prime minister's, and those of staff and appointees.
SELECT kind, year(disclosed_date) AS year, count(*) FILTER (is_elected) AS elected,
    count(*) FILTER (is_elected AND is_prime_minister) AS prime_minister, count(*) FILTER (NOT is_elected) AS others
FROM declarations WHERE disclosed_date IS NOT NULL GROUP BY ALL ORDER BY year, kind;
