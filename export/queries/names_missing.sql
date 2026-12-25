-- Records of {table} without a name in {column}, by the reason (ingest/names.py), and what they are worth. They are
-- in every total and in no ranking. {scope} says which records are meant. Needs setup_named.sql.
SELECT {column}_name_kind AS kind, count(*) AS records, coalesce(sum({amount}), 0) AS value
FROM {table} WHERE {column} IS NULL AND {scope} GROUP BY ALL ORDER BY kind;
