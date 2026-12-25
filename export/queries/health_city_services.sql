-- The City of Toronto's health and long-term care services: what each cost in the year (without
-- depreciation, counted as the basis city_spending does), and what the Province and Ottawa gave for
-- it, from the City's yearly return (schedules 40 and 12). The rest is property tax, fees and other
-- City money. Charges from other City services, such as payroll and computers, are not in the cost, and
-- a grant can be for those or for another year, so one year's grants can exceed the cost.
-- "Assistance to Seniors" is mostly the City's care homes.
WITH lines AS (
    SELECT marsyear::INTEGER AS year, upper(regexp_extract(slc, '(?i)slc\.([0-9]+[A-Z])\.', 1)) AS schedule,
        regexp_extract(slc, '\.L([0-9]+)\.', 1) AS line, regexp_extract(slc, '\.C01\.([0-9]+)$', 1) AS field,
        trim(schedule_line_desc) AS service, TRY_CAST(amount AS DECIMAL(18, 2)) AS amount
    FROM raw.fir_toronto WHERE datatype_desc = 'currency'
)
SELECT make_date(year, 1, 1) AS year_start, line, max(service) FILTER (schedule = '40X') AS service,
    max(amount) FILTER (schedule = '40X' AND field = '07')
        - coalesce(max(amount) FILTER (schedule = '40X' AND field = '16'), 0) AS cost,
    max(amount) FILTER (schedule = '12X' AND field = '01') AS from_province,
    max(amount) FILTER (schedule = '12X' AND field = '02') AS from_ottawa,
    max(amount) FILTER (schedule = '12X' AND field = '04') AS fees
FROM lines WHERE schedule IN ('12X', '40X') AND line IN ('1010', '1030', '1035', '1220') AND year >= 2009
GROUP BY ALL HAVING cost IS NOT NULL ORDER BY year_start, line;
