-- Federal, provincial, territorial and local governments as one, newest year, by sector
-- (StatCan 10-10-0005). Transfers between them are already taken out. Interest is its own
-- sector, as everywhere else; it is a part of function 701.
WITH found AS (
    SELECT * FROM raw.cofog
    WHERE table_id = '10-10-0005' AND component = 'Consolidated Canadian general government' AND geography = 'Canada'
      AND ref_year = (SELECT max(ref_year) FROM raw.cofog WHERE table_id = '10-10-0005')
), interest AS (
    SELECT coalesce(sum(amount), 0) AS amount FROM found WHERE function_code = '7017'
)
SELECT make_date(ref_year, 4, 1) AS year_start, sector, sum(amount) AS amount FROM (
    SELECT ref_year, sector, f.amount - CASE WHEN function_code = '701' THEN i.amount ELSE 0 END AS amount
    FROM found f, interest i WHERE is_top_level
    UNION ALL SELECT DISTINCT ref_year, 'Debt charges', i.amount FROM found, interest i
) GROUP BY ALL HAVING sum(amount) > 0 ORDER BY amount DESC, sector;
