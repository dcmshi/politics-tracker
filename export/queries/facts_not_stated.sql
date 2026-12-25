-- Records of one source whose publisher gives no name (see ingest/names.py), and how much they are worth.
SELECT count(*) AS records, coalesce(sum({amount}), 0) AS amount FROM {table} WHERE source = $source AND {column} IS NULL;
