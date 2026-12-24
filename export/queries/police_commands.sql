-- Toronto police: approved budget and actual spending by command, in the newest year that
-- has both. Gross: revenue is left out. Published for the police only; no other division
-- publishes actual spending as data.
WITH rows AS (
    SELECT * FROM raw.toronto_police_by_command WHERE category NOT IN ('Revenues', 'Not_Used')
), years AS (
    SELECT year FROM rows GROUP BY year
    HAVING bool_or(budget_type = 'Approved Budget') AND bool_or(budget_type = 'Actual Expenditures')
)
SELECT year, command,
    sum(amount::DECIMAL(18, 2)) FILTER (budget_type = 'Approved Budget') AS budget,
    sum(amount::DECIMAL(18, 2)) FILTER (budget_type = 'Actual Expenditures') AS actual
FROM rows WHERE year = (SELECT max(year) FROM years)
GROUP BY ALL ORDER BY budget DESC, command;
