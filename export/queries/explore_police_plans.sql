-- Toronto police: approved budget beside actual spending, by command. The only City
-- organization that publishes both as data. Revenue is left out.
SELECT make_date(p.year::INTEGER, 1, 1) AS year_start, n.organization_id, p.command AS program, 'budget' AS plan_measure,
    sum(p.amount::DECIMAL(18, 2)) FILTER (p.budget_type = 'Approved Budget') AS plan,
    sum(p.amount::DECIMAL(18, 2)) FILTER (p.budget_type = 'Actual Expenditures') AS actual
FROM raw.toronto_police_by_command p
CROSS JOIN (SELECT DISTINCT n.organization_id FROM core.spending s
            JOIN core.organization_names n ON n.level = s.level AND n.published_name = s.organization
            WHERE s.source = $source) n
WHERE p.category NOT IN ('Revenues', 'Not_Used')
GROUP BY ALL HAVING plan IS NOT NULL AND actual IS NOT NULL
ORDER BY year_start, program;
