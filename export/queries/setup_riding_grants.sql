-- TEMP TABLE riding_grants: federal grants since the member list begins, each with the member
-- who held the recipient's riding on the day of the agreement, or the reason there is none.
-- A date after the file was loaded cannot be matched to anyone.
CREATE OR REPLACE TEMP TABLE riding_grants AS
WITH known AS (
    SELECT min(start_date) AS first_day FROM core.member_terms WHERE level = 'federal'
      AND start_date >= DATE '2015-10-19'
), loaded AS (
    SELECT coalesce(max(loaded_at)::DATE, DATE '1970-01-01') AS last_day FROM core.load_log WHERE source = 'federal.grants'
)
SELECT g.grant_id, make_date(year(g.agreement_date - INTERVAL 3 MONTH), 4, 1) AS year_start, g.recipient, g.value,
    r.district_key, m.person_id, m.person_name, m.party, m.district, m.province,
    CASE WHEN g.district IS NULL THEN 'no_riding_stated'
         WHEN r.district_key IS NULL THEN 'riding_not_recognized'
         WHEN g.agreement_date > last_day THEN 'dated_after_publication'
         WHEN m.person_id IS NULL THEN 'no_member_that_day' ELSE 'linked' END AS outcome
FROM core.grants g CROSS JOIN known CROSS JOIN loaded
LEFT JOIN core.riding_names r ON r.published_name = g.district
LEFT JOIN core.member_terms m ON m.level = 'federal' AND m.district_key = r.district_key
    AND g.agreement_date BETWEEN m.start_date AND coalesce(m.end_date, last_day) AND g.agreement_date <= last_day
WHERE g.level = 'federal' AND g.agreement_date >= first_day;
