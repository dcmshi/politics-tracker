-- Newest checked pay rate per role.
SELECT * FROM raw.politician_pay
QUALIFY row_number() OVER (PARTITION BY level, role ORDER BY effective_date DESC) = 1
ORDER BY level, role LIKE '%_additional', annual_salary DESC, role;
