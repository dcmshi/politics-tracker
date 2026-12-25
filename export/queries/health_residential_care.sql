-- Income and costs of Ontario's nursing and residential care homes, public and private, by year.
-- Takes in homes for people with disabilities, mental illness or addictions. Residents' own payments
-- are part of the income, so this is not public spending.
SELECT make_date(ref_year, 1, 1) AS year_start, operator,
    max(amount) FILTER (line = 'Operating revenue') AS revenue,
    max(amount) FILTER (line = 'Operating expenses') AS expense,
    max(amount) FILTER (line LIKE 'Salaries%') AS pay
FROM raw.statcan_residential_care WHERE geography = 'Ontario' GROUP BY ALL ORDER BY year_start, operator;
