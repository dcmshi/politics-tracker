-- What each organization-level source holds per year; decides which source a page uses.
SELECT level, source, fiscal_year, year_start, any_value(budget_measure) AS budget_measure,
    count(DISTINCT organization) AS organizations,
    sum(actual) AS actual, sum(budget) AS budget, bool_and(is_complete) AS is_complete
FROM annual_spending GROUP BY ALL ORDER BY level, source, year_start;
