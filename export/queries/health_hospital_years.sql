-- The years in which the health ministry's payments name each hospital corporation.
SELECT DISTINCT make_date(year(period_start), 4, 1) AS year_start
FROM core.payments
WHERE source = 'ontario.payments' AND upper(program) IN ('OPERATION OF HOSPITALS', 'SPECIALTY PSYCHIATRIC HOSPITALS')
ORDER BY year_start;
