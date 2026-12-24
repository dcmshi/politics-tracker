-- All MPs' office expenses per quarter and category, including offices of vacant ridings.
-- staff_salaries pays the MP's employees. The MP's own pay is not in this source.
SELECT period_start, category, sum(amount) AS amount
FROM core.expenses WHERE source = 'parliament.commons_expenses'
GROUP BY ALL ORDER BY period_start, category;
