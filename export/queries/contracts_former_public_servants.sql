-- Federal contracts whose vendor was declared to be a former public servant receiving a pension.
SELECT count(*) AS contracts, sum(contract_value::DECIMAL(18, 2)) AS value
FROM raw.federal_contracts
WHERE is_latest AND former_public_servant = 'Y'
  AND contract_date >= $first AND contract_date < $last + INTERVAL 1 YEAR;
