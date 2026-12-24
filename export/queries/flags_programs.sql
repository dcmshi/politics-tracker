-- Programs whose actual spending in one source and year was far from budget. Left out:
-- * "Other Programs" lines and unallocated funds: accounting offsets and reserves, not programs;
-- * the Treasury Board Secretariat, whose budget is mostly handed to other departments;
-- * programs with no actual figure at all, which may have been renamed or moved.
SELECT level, organization, program, year_start, fiscal_year, sum(budget) AS budget, sum(actual) AS actual
FROM annual_spending
WHERE source = $source AND fiscal_year = $fiscal_year
  AND program IS NOT NULL AND program <> 'Other Programs'
  AND organization NOT IN ('Unallocated Funds', 'Contingency Fund', 'Treasury Board Secretariat')
GROUP BY ALL
HAVING sum(budget) >= $min_budget AND sum(actual) IS NOT NULL AND sum(actual) >= 0
   AND (sum(actual) / sum(budget) - 1 <= -$under OR sum(actual) / sum(budget) - 1 >= $over)
ORDER BY level, organization, program;
