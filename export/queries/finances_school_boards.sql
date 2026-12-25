-- What each Ontario school board planned, spent and took in in a school year, and the year's result.
-- Grants for earlier years are NULL in a database loaded before the boards' schedule of revenue was kept.
SELECT fiscal_year, period_start AS year_start, organization AS board,
    sum(amount) FILTER (item = 'Total Expense Category' AND measure = 'budget') AS budget,
    sum(amount) FILTER (item = 'Total Expense Category' AND measure = 'actual') AS spent,
    sum(amount) FILTER (item = 'Total Revenue Category' AND measure = 'budget') AS planned_revenue,
    sum(amount) FILTER (item = 'Total Revenue Category' AND measure = 'actual') AS revenue,
    sum(amount) FILTER (item = 'Grants for earlier years' AND measure = 'actual') AS earlier_grants,
    sum(amount) FILTER (item = 'Administration Expenses' AND measure = 'actual') AS administration,
    sum(amount) FILTER (item = 'Annual Surplus (Deficit)' AND measure = 'actual') AS surplus
FROM core.finances WHERE source = 'ontario_finances.school_board_finances'
GROUP BY ALL ORDER BY year_start, board;
