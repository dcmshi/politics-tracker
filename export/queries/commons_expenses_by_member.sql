-- Expenses per MP over the newest complete fiscal year, for members whose office paid more
-- than $10,000 in staff salaries in the newest quarter. That is how sitting members are
-- told apart from former ones, whose offices still file small closing bills.
WITH e AS (
    SELECT *, regexp_replace(split_part(person_name, ', ', 2), '^(Right )?Hon\. ', '')
              || ' ' || split_part(person_name, ', ', 1) AS name
    FROM core.expenses WHERE source = 'parliament.commons_expenses' AND role = 'mp'
), newest AS (
    SELECT person_name, any_value(name) AS name, max(party) AS party, max(district) AS district
    FROM e WHERE period_start = (SELECT max(period_start) FROM e)
    GROUP BY person_name HAVING sum(amount) FILTER (category = 'staff_salaries') > 10000
)
SELECT n.name, n.party, n.district,
    sum(amount) FILTER (category = 'staff_salaries') AS staff_salaries,
    sum(amount) FILTER (category = 'travel') AS travel,
    sum(amount) FILTER (category = 'hospitality') AS hospitality,
    sum(amount) FILTER (category = 'contracts') AS contracts,
    sum(amount) AS total
FROM newest n LEFT JOIN e ON e.person_name = n.person_name AND e.period_start BETWEEN $first AND $last
GROUP BY ALL ORDER BY total DESC NULLS LAST, n.name;
