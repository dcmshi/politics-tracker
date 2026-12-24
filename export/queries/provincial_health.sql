-- What the province itself pays for health per year (CIHI, table O.1). The payer 'Public' holds
-- it too, and rows other than the total are parts of it. CIHI turns fiscal years into calendar years.
SELECT make_date(year, 1, 1) AS year_start, is_forecast, current_dollars AS amount
FROM raw.cihi_ontario_health_spending
WHERE payer = 'Provincial Government' AND use_of_funds = 'Total' AND current_dollars IS NOT NULL
ORDER BY year;
