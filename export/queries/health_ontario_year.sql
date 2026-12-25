-- Ontario's health ministries by year: what they spent (audited accounts), beside the Canada
-- Health Transfer paid to Ontario (Public Accounts of Canada), and who the money is for.
-- The transfer goes into Ontario's general revenue: the share says how large it is next to health
-- spending, not which services it paid for. Only cash is counted. In 1977 Ottawa also gave up tax
-- room to the provinces; Ottawa counts that as support for health and the provinces do not.
-- Before 2009-10 the transfer is published together with the one for social programs.
WITH spent AS (
    SELECT make_date(year(period_start), 4, 1) AS year_start, sum(amount) AS spending
    FROM core.spending
    WHERE source = 'ontario.ministry_statements' AND sector = 'Health' AND measure = 'actual' GROUP BY ALL
), paid AS (
    SELECT make_date(left(fiscal_year, 4)::INTEGER, 4, 1) AS year_start, sum(amount) AS health_transfer
    FROM raw.federal_transfers_by_province
    WHERE province = 'Ontario' AND transfer ILIKE 'canada health transfer' GROUP BY ALL
), people AS (
    SELECT make_date(year(period_date), 4, 1) AS year_start,
        avg(value) FILTER (series = 'population_65_plus') AS people_65_plus,
        avg(value) FILTER (series = 'population_80_plus') AS people_80_plus
    FROM core.reference_series WHERE geography = 'Ontario' AND series LIKE 'population\_%' ESCAPE '\' GROUP BY ALL
)
SELECT year_start, spending, health_transfer, health_transfer / spending AS transfer_share, people_65_plus, people_80_plus
FROM paid FULL JOIN spent USING (year_start) LEFT JOIN people USING (year_start)
ORDER BY year_start;
