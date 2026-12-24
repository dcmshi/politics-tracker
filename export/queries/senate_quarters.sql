-- Newest quarter of Senate expenses.
SELECT max(period_start) AS newest FROM core.expenses WHERE role = 'senator';
