-- Base pay of an MP in force on July 1 of each year (Library of Parliament). Before
-- November 1953 pay depended on the number of sitting days, so the series starts in 1954.
WITH rates AS (
    SELECT effective_date, max(annual_amount) AS rate FROM raw.politician_pay_history
    WHERE role = 'Member of the House of Commons' AND kind = 'base' AND annual_amount IS NOT NULL
      AND effective_date >= DATE '1953-11-01'
    GROUP BY effective_date
), years AS (
    SELECT unnest(range(1954, (SELECT year(max(effective_date)) + 1 FROM rates))) AS year
)
SELECT y.year, arg_max(r.rate, r.effective_date) AS rate
FROM years y JOIN rates r ON r.effective_date <= make_date(y.year, 7, 1)
GROUP BY y.year ORDER BY y.year;
