-- Each federal Crown corporation in each year: what it earned from others, what it got from the
-- government and its bodies, what it cost, its result, and what it paid its owner.
-- * from_government: mostly money from Parliament, but also what other public bodies paid it.
-- * dividends are published as a negative change in equity; here they are what was paid.
SELECT fiscal_year, period_start AS year_start, organization,
    statement LIKE 'Self-supporting%' AS is_self_supporting,
    sum(amount) FILTER (item = 'Revenues' AND detail = 'Third parties') AS from_others,
    sum(amount) FILTER (item = 'Revenues' AND detail LIKE 'Government%') AS from_government,
    sum(amount) FILTER (item = 'Expenses') AS expenses,
    sum(amount) FILTER (item = 'Net income (loss)') AS net_income,
    -sum(amount) FILTER (item = 'Equity transactions with the Government' AND detail = 'Dividends') AS dividends
FROM core.finances
WHERE source = 'federal_finances.crown_corporations' AND statement LIKE '%: results' AND organization NOT LIKE '%adjustments' AND organization NOT LIKE 'Conversion to%'
GROUP BY ALL ORDER BY year_start, organization;
