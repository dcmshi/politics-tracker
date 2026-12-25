-- TEMP TABLE declarations: core.ethics_disclosures, with whether the person was elected or in cabinet.
-- * is_elected: the declaration is under the Code, which binds MPs only; or its role is a cabinet one; or
--   an MP of that name sat then. Everyone else is staff or an appointee, who is counted and never named.
-- * is_prime_minister: made by whoever was prime minister on the day.
-- * name_key matches the one in office_purchases and in the list of members.
CREATE OR REPLACE TEMP TABLE declarations AS
WITH published AS (
    SELECT *, lower(strip_accents(person_name)) AS name_key FROM core.ethics_disclosures
), sitting AS (
    -- Ministers can take office shortly before they are elected, and declare something after they leave.
    SELECT lower(strip_accents(person_name)) AS name_key, start_date - INTERVAL 90 DAY AS first_day,
        coalesce(end_date, DATE '9998-12-31') + INTERVAL 1 YEAR AS last_day
    FROM core.member_terms WHERE level = 'federal'
    UNION ALL
    -- As the House writes their names, which is how they sign their declarations too.
    SELECT lower(strip_accents(trim(regexp_replace(person_name, '^([^,]+)[,.] *((Right )?Hon\. *)?(.*)$', '\4 \1')))),
        min(period_start) - INTERVAL 90 DAY, max(period_end) + INTERVAL 1 YEAR
    FROM core.expenses WHERE source = 'parliament.commons_expenses' AND role = 'mp' GROUP BY ALL
), leaders AS (
    SELECT lower(strip_accents(leader)) AS name_key, start_date, coalesce(end_date, DATE '9999-12-31') AS end_date
    FROM core.governments WHERE level = 'federal'
)
SELECT p.*,
    rules = 'Code' OR regexp_matches(coalesce(role, ''), $${cabinet}$$, 'i') OR EXISTS (
        FROM sitting s WHERE s.name_key = p.name_key AND p.disclosed_date BETWEEN s.first_day AND s.last_day
    ) AS is_elected,
    EXISTS (
        FROM leaders l WHERE l.name_key = p.name_key AND p.disclosed_date BETWEEN l.start_date AND l.end_date
    ) AS is_prime_minister
FROM published p;
