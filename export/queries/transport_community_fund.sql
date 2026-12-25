-- What the Canada Community-Building Fund sets aside for each recipient: newest fiscal year, the one before, and all years.
WITH newest AS (SELECT max(fiscal_year) AS year FROM raw.community_building_fund),
    before AS (SELECT max(fiscal_year) AS year FROM raw.community_building_fund WHERE fiscal_year < (SELECT year FROM newest))
SELECT recipient, recipient_type, province, (SELECT year FROM newest) AS fiscal_year, min(fiscal_year) AS first_year,
    sum(amount) FILTER (fiscal_year = (SELECT year FROM newest)) AS amount,
    sum(amount) FILTER (fiscal_year = (SELECT year FROM before)) AS prior_amount, sum(amount) AS all_years
FROM raw.community_building_fund
GROUP BY recipient, recipient_type, province ORDER BY amount DESC NULLS LAST, province, recipient;
