-- The groups of possible_duplicates, the most repeated money first. repeated is what the group adds to a
-- total beyond its largest record: what would be counted twice if all were one agreement.
SELECT kind, level, group_id, mode(organization ORDER BY organization) AS organization, mode(name ORDER BY name) AS name, day, agreed,
    count(*) AS records, max(value) AS value, sum(value) - max(value) AS repeated,
    list(reference ORDER BY reference) AS "references"
FROM possible_duplicates GROUP BY kind, level, group_id, name_key, day, agreed
ORDER BY repeated DESC, kind, level, group_id, name;
