-- The books of all Ontario hospitals and other health institutions together, by year: income (and the
-- part that is grants, nearly all from the province), costs, pay, and goods and services. This is
-- mostly the province's health spending seen from the other side: never add the two.
SELECT make_date(ref_year, 4, 1) AS year_start,
    max(amount) FILTER (line = 'Revenue [1]') AS revenue,
    max(amount) FILTER (line = 'Grants, revenue [13]') AS grants,
    max(amount) FILTER (line = 'Sales of goods and services [142]') AS sales,
    max(amount) FILTER (line = 'Expense [2]') AS expense,
    max(amount) FILTER (line = 'Compensation of employees [21]') AS pay,
    max(amount) FILTER (line = 'Use of goods and services [22]') AS goods_and_services,
    bool_or(status = 'preliminary') AS is_preliminary
FROM raw.statcan_health_institutions WHERE kind = 'flow' GROUP BY ALL ORDER BY year_start;
