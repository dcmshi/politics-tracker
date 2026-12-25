-- Contributions to riding associations and candidates per riding and party, over the years asked for.
-- riding_key matches district_key in core.member_terms (see riding_key() in ingest/accountability.py).
SELECT level, regexp_replace(lower(strip_accents(regexp_replace(district, '\([^)]*\)', ' ', 'g'))), '[^a-z0-9]', '', 'g') AS riding_key,
    any_value(district) AS district, party, recipient_type, sum(amount) AS amount, count(*) AS entries
FROM core.donations
WHERE level = $level AND year BETWEEN $first AND $last AND district IS NOT NULL
  AND recipient_type IN ('riding_association', 'candidate') AND NOT counted_elsewhere
GROUP BY ALL HAVING count(*) >= $fewest ORDER BY riding_key, party, recipient_type;
