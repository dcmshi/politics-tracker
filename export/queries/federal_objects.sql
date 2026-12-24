-- What federal departments spent money on (salaries, transfers, equipment...), newest year.
-- The two negative lines are revenue departments earn themselves; they are left out.
SELECT fiscal_year, period_end, category, sum(amount) AS amount
FROM core.spending
WHERE source = 'federal.infobase_object' AND measure = 'actual'
  AND period_start = (SELECT max(period_start) FROM core.spending WHERE source = 'federal.infobase_object')
GROUP BY ALL HAVING sum(amount) > 0 ORDER BY amount DESC, category;
