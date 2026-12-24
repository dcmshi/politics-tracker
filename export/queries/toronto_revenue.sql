-- Where the City's operating money comes from, newest approved budget. The files put
-- property tax inside "Other Revenue". Charges between divisions are left out.
SELECT fiscal_year, category, sum(amount) AS amount
FROM core.spending
WHERE source = 'toronto.operating_budget' AND measure = 'revenue'
  AND period_start = (SELECT max(period_start) FROM core.spending
                      WHERE source = 'toronto.operating_budget' AND measure = 'revenue')
  AND category NOT ILIKE 'inter-divisional%'
GROUP BY ALL HAVING sum(amount) > 0 ORDER BY amount DESC, category;
