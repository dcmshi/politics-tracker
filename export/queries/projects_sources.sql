-- Each list's date: the one in its file name or, where there is none, the day it was loaded.
SELECT p.level, p.source,
    coalesce(max(try_strptime(regexp_extract(p.source_file, '(20\d{6})', 1), '%Y%m%d')::DATE), max(l.loaded_at)::DATE) AS as_of
FROM projects p LEFT JOIN core.load_log l USING (source)
GROUP BY p.level, p.source ORDER BY p.level, p.source;
