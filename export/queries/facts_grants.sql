-- Federal grants that repeat another in everything a reader would compare, under another id.
SELECT count(*) AS repeats, coalesce(sum(value), 0) AS value FROM (
    SELECT value FROM core.grants WHERE level = 'federal'
    QUALIFY row_number() OVER (
        PARTITION BY organization, program, recipient, agreement_date, end_date, value, description ORDER BY grant_id) > 1
);
