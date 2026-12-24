-- Toronto council members' published expenses, per member, year and type. Recoveries are negative.
SELECT person_name AS name, max(district) AS district, year(period_start) AS year,
    CASE WHEN month(max(period_end)) = 12 THEN year(period_start)::VARCHAR
         ELSE 'Jan to ' || strftime(max(period_end), '%b %Y') END AS period_label,
    category, sum(amount) AS amount
FROM core.expenses
WHERE level = 'toronto' AND role IN ('councillor', 'mayor') AND person_name IS NOT NULL
GROUP BY person_name, year(period_start), category ORDER BY year DESC, amount DESC, name, category;
