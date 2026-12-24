-- The same source by year and organization (a ministry, or a City service). The sector is
-- the one that gets most of the money.
-- The 'Transportation' line works around a mapping slip: the pattern '%Sport%' in
-- ingest/seeds/sector_map.csv also matches "Transportation". It does nothing once fixed.
WITH parts AS (
    SELECT level, fiscal_year, period_start,
        -- Older years write "Ministry Of The Environment And ..."; use the newer short form.
        CASE WHEN level = 'ontario' THEN replace(replace(replace(regexp_replace(organization, '^Ministry [Oo]f ([Tt]he )?', ''),
                 ' Of ', ' of '), ' And ', ' and '), ' The ', ' the ') ELSE organization END AS organization,
        any_value(program) AS program,
        CASE WHEN level = 'ontario' AND organization LIKE '%Transportation' THEN 'Transportation and infrastructure'
             ELSE coalesce(sector, 'Other') END AS sector,
        sum(amount) AS amount
    FROM core.spending
    WHERE source = $source AND grain = 'year' AND measure = 'actual' AND organization IS NOT NULL
    GROUP BY 1, 2, 3, 4, 6
)
SELECT fiscal_year, period_start AS year_start, organization,
    CASE WHEN level = 'toronto' THEN any_value(program) END AS program,
    arg_max(sector, amount) AS sector, sum(amount) AS actual
FROM parts GROUP BY level, fiscal_year, period_start, organization
HAVING round(sum(amount)) <> 0
ORDER BY year_start DESC, actual DESC, organization;
