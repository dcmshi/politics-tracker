-- Expense lines of each member by kind of purchase and fiscal year.
SELECT role, name_key, start_year, kind_of_purchase, sum(amount) AS amount, count(*) AS lines
FROM office_purchases GROUP BY ALL ORDER BY role, name_key, start_year DESC, kind_of_purchase;
