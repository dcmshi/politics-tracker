-- What current MPs and ministers have declared, by kind, since a given day. Only people in an elected
-- or cabinet role: staff and appointees are in the totals by kind, not by name.
SELECT person_name AS name, kind, count(*) AS declarations, max(disclosed_date) AS newest
FROM core.ethics_disclosures
WHERE disclosed_date >= $since AND kind IN ('gift', 'sponsored_travel', 'travel', 'recusal', 'agreed_measure')
  AND (rules = 'Code' OR role ILIKE 'member of parliament%' OR role ILIKE '%minister of%' OR role ILIKE 'parliamentary secretary%')
GROUP BY ALL ORDER BY name, kind;
