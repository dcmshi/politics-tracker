-- The same source by year and organization (a ministry, or a City service). The sector is
-- the one that gets most of the money.
WITH parts AS (
    SELECT level, fiscal_year, period_start,
        -- Older years write "Ministry Of The Environment And ..."; use the newer short form.
        CASE WHEN level = 'ontario' THEN replace(replace(replace(regexp_replace(organization, '^Ministry [Oo]f ([Tt]he )?', ''),
                 ' Of ', ' of '), ' And ', ' and '), ' The ', ' the ') ELSE organization END AS organization,
        min(program) AS program,
        coalesce(sector, 'Other') AS sector,
        sum(amount) AS amount
    FROM core.spending
    WHERE source = $source AND grain = 'year' AND measure = 'actual' AND organization IS NOT NULL
    GROUP BY 1, 2, 3, 4, 6
)
SELECT fiscal_year, period_start AS year_start, organization,
    CASE WHEN level = 'toronto' THEN min(program) END AS program,
    arg_max(sector, (amount, sector)) AS sector, sum(amount) AS actual
FROM parts GROUP BY level, fiscal_year, period_start, organization
HAVING round(sum(amount)) <> 0
ORDER BY year_start DESC, actual DESC, organization;
