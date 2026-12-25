-- What the health ministry paid each hospital corporation to run, by year, and the change from the
-- year starting $first to the newest: as paid, and per person after inflation. Large building
-- projects, drugs and other programs are not in it. Until 2019-20 the same money is listed by region
-- under other names, so there is no earlier figure. Needs setup_vendor_key.sql, which joins spellings
-- of one name. A corporation that merged or took a new name is two rows, without a change.
WITH paid AS (
    SELECT vendor_key(payee) AS hospital_key, max_by(payee, period_start) AS hospital,
        make_date(year(period_start), 4, 1) AS year_start, sum(amount) AS amount
    FROM named_payments
    WHERE source = 'ontario.payments' AND upper(program) IN ('OPERATION OF HOSPITALS', 'SPECIALTY PSYCHIATRIC HOSPITALS')
    GROUP BY hospital_key, year_start
), years AS (
    SELECT year_start,
        (SELECT avg(value) FROM core.reference_series WHERE series = 'cpi' AND geography = 'Ontario'
            AND period_date BETWEEN year_start AND year_start + INTERVAL 1 YEAR - INTERVAL 1 DAY)
        * (SELECT avg(value) FROM core.reference_series WHERE series = 'population' AND geography = 'Ontario'
            AND period_date BETWEEN year_start AND year_start + INTERVAL 1 YEAR - INTERVAL 1 DAY) AS prices_and_people
    FROM (SELECT DISTINCT year_start FROM paid)
), ends AS (
    SELECT f.hospital_key, l.amount / f.amount AS growth, y.prices_and_people / b.prices_and_people AS needed
    FROM paid f JOIN paid l USING (hospital_key)
    JOIN years b ON b.year_start = f.year_start JOIN years y ON y.year_start = l.year_start
    WHERE f.year_start = $first AND l.year_start = (SELECT max(year_start) FROM years)
      AND l.year_start > f.year_start AND f.amount > 0
), names AS (
    SELECT hospital_key, max_by(hospital, year_start) AS hospital FROM paid GROUP BY ALL
)
SELECT hospital_key, n.hospital, p.year_start, p.amount,
    growth - 1 AS change, growth / needed - 1 AS real_change_per_person
FROM paid p JOIN names n USING (hospital_key) LEFT JOIN ends USING (hospital_key)
ORDER BY p.year_start, p.amount DESC, hospital_key;
