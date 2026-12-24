-- Expenses per member of the Ontario legislature over the newest fiscal year in the data.
-- Empty until that source is loaded.
SELECT person_name AS name, max(party) AS party, max(district) AS district,
    (SELECT max(period_start) FROM core.expenses WHERE role = 'mpp') AS newest,
    sum(amount) FILTER (category = 'staff_salaries') AS staff_salaries,
    sum(amount) FILTER (category = 'travel') AS travel,
    sum(amount) FILTER (category = 'hospitality') AS hospitality,
    sum(amount) FILTER (category = 'contracts') AS contracts,
    sum(amount) FILTER (category IN ('office', 'purchasing_card', 'other')) AS office_other,
    sum(amount) AS total
FROM core.expenses
WHERE role = 'mpp' AND person_name IS NOT NULL
  AND year(period_start - INTERVAL 3 MONTH) = (SELECT max(year(period_start - INTERVAL 3 MONTH)) FROM core.expenses WHERE role = 'mpp')
GROUP BY person_name ORDER BY total DESC, name;
