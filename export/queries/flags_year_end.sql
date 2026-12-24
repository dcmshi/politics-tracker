-- Share of an organization's yearly records that fall in the last month of the fiscal year
-- (March federally, December in Toronto). COUNTS of contracts are used, not value, so that
-- one very large contract signed in March does not set the flag. Purchasing cards use value.
-- An even spread would be 8.3%.
SELECT level, organization, count(*) AS records, sum(value) AS total_value,
    count(*) FILTER (month(contract_date) = CASE level WHEN 'toronto' THEN 12 ELSE 3 END) / count(*) AS share,
    sum(value) FILTER (month(contract_date) = CASE level WHEN 'toronto' THEN 12 ELSE 3 END) AS month_value,
    'contracts' AS kind
FROM contracts
WHERE organization IS NOT NULL
  AND year_start = CASE level WHEN 'toronto' THEN $year_toronto ELSE $year_federal END
GROUP BY ALL HAVING count(*) >= $min_records
UNION ALL
SELECT 'toronto', organization, count(*), sum(amount),
    sum(amount) FILTER (month(period_start) = 12) / sum(amount),
    sum(amount) FILTER (month(period_start) = 12), 'cards'
FROM core.expenses
WHERE source = 'toronto.pcards' AND year(period_start) = year($year_toronto)
GROUP BY organization HAVING sum(amount) >= $min_card_value
ORDER BY level, kind, organization;
