-- Money that is not a government's spending in the year: contracts, agreements, payments and
-- capital plans, by source and year. Each source is another measure; none is added to spending.
-- is_plan: approved for a whole year at once, so it is complete before the year is over.
SELECT level, source, year_start, sum(value) AS amount, false AS is_plan FROM contracts WHERE year_start IS NOT NULL GROUP BY ALL
UNION ALL
SELECT level, source, CASE WHEN level = 'toronto' THEN date_trunc('year', agreement_date)::DATE
        ELSE make_date(year(agreement_date - INTERVAL 3 MONTH), 4, 1) END AS year_start, sum(value), false
FROM core.grants WHERE agreement_date IS NOT NULL GROUP BY ALL
UNION ALL
SELECT level, source, period_start, sum(amount), false FROM core.payments GROUP BY ALL
UNION ALL
SELECT level, source, period_start, sum(amount), true FROM core.spending
WHERE source = 'toronto.capital_budget' AND measure = 'budget' GROUP BY ALL
ORDER BY ALL;
