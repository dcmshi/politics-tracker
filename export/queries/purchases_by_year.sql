-- Expense lines by kind of purchase over one fiscal year, for one chamber.
SELECT kind_of_purchase, sum(amount) AS amount, count(*) AS lines
FROM office_purchases WHERE role = $role AND start_year = $year GROUP BY ALL ORDER BY amount DESC, kind_of_purchase;
