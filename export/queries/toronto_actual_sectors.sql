-- What Toronto actually spent by sector and year (provincial Financial Information Return),
-- arranged like Statistics Canada's by-function table so it can sit beside the federal and
-- Ontario lines: depreciation is left out, and interest on debt is its own sector.
-- public_housing is split out because its accounting changed in 2013 (net of rent and
-- subsidies after that) and it carries negative transfers in 2014-2022: it is not a trend.
SELECT period_start AS year_start,
    CASE WHEN category = 'Interest on Long Term Debt' THEN 'Debt charges' ELSE coalesce(sector, 'Other') END AS sector,
    sum(amount) AS amount,
    coalesce(sum(amount) FILTER (organization = 'Public housing' AND category <> 'Interest on Long Term Debt'), 0) AS public_housing
FROM core.spending
WHERE source = 'legislatures.fir_toronto' AND grain = 'year' AND measure = 'actual' AND category <> 'Amortization'
GROUP BY ALL ORDER BY year_start, sector;
