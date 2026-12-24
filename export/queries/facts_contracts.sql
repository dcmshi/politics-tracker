-- Fiscal years in which the award method of many federal contracts is not stated.
SELECT make_date(year(contract_date - INTERVAL 3 MONTH), 4, 1) AS year_start,
    count(*) FILTER (procurement_method = 'unknown') / count(*) AS unknown_share
FROM core.contracts WHERE source = 'federal.contracts' AND contract_date >= $from
GROUP BY year_start HAVING unknown_share >= 0.1 ORDER BY year_start;
