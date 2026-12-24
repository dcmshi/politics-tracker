-- Expenses per MP over the newest complete fiscal year, for members whose office paid more
-- than $10,000 in staff salaries in the newest quarter. That is how sitting members are
-- told apart from former ones, whose offices still file small closing bills.
-- Quarters are joined on the name without title, accents or capitals, because its printed form
-- changes ("van Koeverden, Adam", "Van Koeverden, Hon. Adam").
WITH e AS (
    SELECT *, trim(regexp_replace(person_name, '^([^,]+)[,.] *((Right )?Hon\. *)?(.*)$', '\4 \1')) AS name,
        lower(strip_accents(name)) AS name_key
    FROM core.expenses WHERE source = 'parliament.commons_expenses' AND role = 'mp'
), newest AS (
    SELECT name_key, max(name) AS name, max(party) AS party, max(district) AS district
    FROM e WHERE period_start = (SELECT max(period_start) FROM e)
    GROUP BY name_key HAVING sum(amount) FILTER (category = 'staff_salaries') > 10000
)
SELECT n.name, n.party, n.district,
    sum(amount) FILTER (category = 'staff_salaries') AS staff_salaries,
    sum(amount) FILTER (category = 'travel') AS travel,
    sum(amount) FILTER (category = 'hospitality') AS hospitality,
    sum(amount) FILTER (category = 'contracts') AS contracts,
    sum(amount) AS total
FROM newest n LEFT JOIN e ON e.name_key = n.name_key AND e.period_start BETWEEN $first AND $last
GROUP BY ALL ORDER BY total DESC NULLS LAST, n.name;
