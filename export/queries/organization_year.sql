-- One source and year by organization, with budget and actual.
SELECT organization, arg_max(sector, (coalesce(actual, budget), sector)) AS sector, sum(budget) AS budget, sum(actual) AS actual
FROM annual_spending WHERE source = $source AND fiscal_year = $fiscal_year
GROUP BY organization ORDER BY budget DESC NULLS LAST, organization;
