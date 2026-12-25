-- Ontario's gas tax money for transit, by municipality and year, as each counted it as income.
-- A municipality may keep an allocation for later years, so this is not the yearly allocation.
SELECT year, municipality_id, municipality, gas_tax AS amount, gas_tax / sum(gas_tax) OVER (PARTITION BY year) AS share
FROM raw.ontario_municipal_transit WHERE gas_tax IS NOT NULL AND gas_tax <> 0
ORDER BY year, amount DESC, municipality_id;
