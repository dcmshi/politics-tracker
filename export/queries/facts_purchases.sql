-- How much of each quarter's published expense totals the lines add up to, by chamber and kind.
WITH lines AS (
    SELECT role, kind, period_start, sum(amount) AS amount FROM office_purchases GROUP BY ALL
), totals AS (
    SELECT role, CASE category WHEN 'contracts' THEN 'contract' ELSE category END AS kind, period_start, sum(amount) AS amount
    FROM core.expenses
    WHERE source IN ('parliament.commons_expenses', 'legislatures.senate_expenses') AND role IN ('mp', 'senator')
        AND category IN ('travel', 'hospitality', 'contracts')
    GROUP BY ALL
), first_line AS (
    SELECT role, min(period_start) AS day FROM lines GROUP BY role
)
SELECT t.role, t.kind, t.period_start, t.amount AS total, coalesce(l.amount, 0) AS lines
FROM totals t JOIN first_line f ON f.role = t.role AND t.period_start >= f.day
LEFT JOIN lines l ON l.role = t.role AND l.kind = t.kind AND l.period_start = t.period_start
ORDER BY t.role, t.period_start, t.kind;
