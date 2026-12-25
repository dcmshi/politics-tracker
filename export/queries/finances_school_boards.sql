-- What each Ontario school board planned and spent in a school year, and the year's result.
SELECT fiscal_year, period_start AS year_start, organization AS board,
    sum(amount) FILTER (item = 'Total Expense Category' AND measure = 'budget') AS budget,
    sum(amount) FILTER (item = 'Total Expense Category' AND measure = 'actual') AS spent,
    sum(amount) FILTER (item = 'Administration Expenses' AND measure = 'actual') AS administration,
    sum(amount) FILTER (item = 'Annual Surplus (Deficit)' AND measure = 'actual') AS surplus
FROM core.finances WHERE source = 'ontario_finances.school_board_finances'
GROUP BY ALL ORDER BY year_start, board;
