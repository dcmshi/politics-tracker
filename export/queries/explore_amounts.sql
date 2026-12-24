-- One source and measure by year, organization, program, type of spending and sector.
SELECT year_start, organization_id, program, category, sector, sum(amount) AS amount
FROM explore_spending WHERE source = $source AND measure = $measure
GROUP BY ALL ORDER BY year_start, organization_id, program, category, sector;
