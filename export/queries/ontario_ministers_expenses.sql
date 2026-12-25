-- Travel, meal and hospitality claims per Ontario minister and parliamentary assistant in the years
-- asked for. The publisher gives some staff members the title of minister, so a person is named only
-- if a member of the legislature has that surname and a first name that starts alike (Gregory and
-- Greg). Everyone else is in the figures by ministry, unnamed.
WITH members AS (
    SELECT DISTINCT person_name, lower(strip_accents(person_name)) AS name FROM core.member_terms WHERE level = 'ontario'
), claims AS (
    SELECT *, lower(strip_accents(trim(split_part(person_name, ',', 1)))) AS surname,
        left(lower(strip_accents(trim(split_part(person_name, ',', 2)))), 3) AS first_letters
    FROM core.expenses
    WHERE source = 'disclosures.ontario_expenses' AND role IN ('minister', 'parliamentary_assistant')
      AND period_start BETWEEN $first AND $last
)
SELECT m.person_name AS name, c.role, any_value(c.organization) AS ministry,
    sum(c.amount) FILTER (c.category = 'travel') AS travel,
    sum(c.amount) FILTER (c.category = 'hospitality') AS hospitality, sum(c.amount) AS total
FROM claims c JOIN members m ON starts_with(m.name, c.first_letters) AND ends_with(m.name, ' ' || c.surname)
WHERE c.first_letters <> ''
GROUP BY ALL ORDER BY total DESC, name;
