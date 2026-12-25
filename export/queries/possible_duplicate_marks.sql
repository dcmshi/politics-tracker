-- Every record of one government in possible_duplicates, with the reference of another it matches.
SELECT DISTINCT kind, reference, name, value, other_reference FROM possible_duplicates WHERE level = $level ORDER BY ALL;
