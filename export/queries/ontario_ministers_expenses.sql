-- Travel, meal and hospitality claims per Ontario minister and parliamentary assistant in the years
-- asked for. The publisher gives some staff members the title of minister, so a person is named only
-- if one member of the legislature has that surname and a first name that starts alike (Gregory and
-- Greg), or the very same first name where several do. Everyone else is in the figures by ministry, unnamed.
WITH members AS (
    SELECT DISTINCT person_name, lower(strip_accents(person_name)) AS name FROM core.member_terms WHERE level = 'ontario'
), claims AS (
    SELECT *, lower(strip_accents(trim(split_part(person_name, ',', 1)))) AS surname,
        lower(strip_accents(trim(split_part(person_name, ',', 2)))) AS first_name
    FROM core.expenses
    WHERE source = 'disclosures.ontario_expenses' AND role IN ('minister', 'parliamentary_assistant')
      AND period_start BETWEEN $first AND $last
), matches AS (
    SELECT DISTINCT c.person_name AS published, m.person_name AS name, starts_with(m.name, c.first_name || ' ') AS is_exact
    FROM claims c JOIN members m ON starts_with(m.name, left(c.first_name, 3)) AND ends_with(m.name, ' ' || c.surname)
    WHERE c.first_name <> ''
), named AS (
    SELECT published, name FROM matches
    QUALIFY count(*) OVER (PARTITION BY published) = 1
        OR is_exact AND count(*) FILTER (is_exact) OVER (PARTITION BY published) = 1
)
SELECT n.name, c.role, year(c.period_start - INTERVAL 3 MONTH) AS start_year,
    string_agg(DISTINCT c.organization, '; ' ORDER BY c.organization) AS ministry,
    sum(c.amount) FILTER (c.category = 'travel') AS travel,
    sum(c.amount) FILTER (c.category = 'hospitality') AS hospitality, sum(c.amount) AS total
FROM claims c JOIN named n ON n.published = c.person_name
GROUP BY ALL ORDER BY start_year DESC, name, role;
