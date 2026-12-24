-- Where the City's money came from in the newest yearly return, all of it: operating and building.
-- Kinds of "other revenue" worth at least 1% of the whole are named; the rest stay together.
WITH lines AS (
    SELECT fiscal_year, period_end, program, organization, amount, sum(amount) OVER () AS whole
    FROM core.spending
    WHERE source = 'legislatures.fir_toronto' AND measure = 'revenue'
      AND period_start = (SELECT max(period_start) FROM core.spending
                          WHERE source = 'legislatures.fir_toronto' AND measure = 'revenue')
)
SELECT fiscal_year, period_end, whole,
    CASE WHEN program <> 'Other revenue' OR abs(amount) < 0.01 * whole OR organization ILIKE 'other - other%' THEN program
        ELSE regexp_replace(organization, '^Other - |^Deferred revenue earned \((.*)\)$', '\1') END AS label,
    sum(amount) AS amount
FROM lines GROUP BY ALL HAVING sum(amount) <> 0 ORDER BY amount DESC, label;
