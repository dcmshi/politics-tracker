-- Federal grants of a period that name no recipient.
SELECT count(*) AS grants, coalesce(sum(value), 0) AS value
FROM core.grants WHERE level = 'federal' AND agreement_date >= $first AND agreement_date < $last + INTERVAL 1 YEAR AND recipient IS NULL;
