-- Federal grants of a period that are one entry for many recipients ("batch reports", see ingest/names.py), by
-- department, program and fiscal year. Veterans Affairs leaves the program blank and names it in the description.
SELECT organization, left(coalesce(program, description, 'Not stated'), 140) AS program,
    make_date(year(agreement_date - INTERVAL 3 MONTH), 4, 1) AS year_start, count(*) AS entries, sum(value) AS value
FROM named_grants
WHERE level = 'federal' AND recipient_name_kind = 'many'
  AND agreement_date >= $first AND agreement_date < $last + INTERVAL 1 YEAR
GROUP BY ALL ORDER BY organization, program, year_start;
