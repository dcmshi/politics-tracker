-- Yearly spending by sector from StatCan's by-function table (10-10-0024), each government
-- on its own. Transfers are in the payer's AND the receiver's figures, so levels are never added.
SELECT level, period_start AS year_start, sector, sum(amount) AS amount
FROM core.spending
WHERE source = 'reference.cofog_component' AND grain = 'year' AND measure = 'actual'
GROUP BY ALL ORDER BY level, year_start, sector;
