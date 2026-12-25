-- One source and year by organization and program, with budget and actual.
SELECT level, organization, program, sector, sum(budget) AS budget, sum(actual) AS actual
FROM annual_spending WHERE source = $source AND fiscal_year = $fiscal_year
GROUP BY ALL ORDER BY coalesce(sum(actual), sum(budget)) DESC NULLS LAST, organization, program;
