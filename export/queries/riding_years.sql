-- Grants by riding, year and the member who held the riding on each agreement's day. The
-- largest recipient shows when one organization makes up most of a riding's total.
WITH recipients AS (
    SELECT district_key, year_start, person_id, party, recipient, sum(value) AS value, count(*) AS grants
    FROM riding_grants WHERE outcome = 'linked' GROUP BY ALL
)
SELECT r.district_key, year_start, person_id, party, sum(grants)::BIGINT AS grants, coalesce(sum(value), 0) AS value,
    arg_max(recipient, (value, recipient)) FILTER (recipient IS NOT NULL) AS largest_recipient,
    max(value) FILTER (recipient IS NOT NULL) AS largest_value
FROM recipients r GROUP BY ALL ORDER BY district_key, year_start, person_id, party;
