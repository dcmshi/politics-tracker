-- Reports of Toronto's auditor general about the TTC: one row per report, the report itself before its
-- letters and attachments. is_read: whether the analysis step has read it (ingest/analysis.py).
SELECT title, max(published) AS published, arg_min(url, (NOT is_main, source_file)) AS url,
    bool_or(url IN (SELECT url FROM core.document_reads)) AS is_read
FROM raw.auditor_reports
WHERE level = 'toronto' AND regexp_matches(title, '\bTTC\b|Toronto Transit Commission|Wheel-Trans', 'i')
GROUP BY title ORDER BY published DESC NULLS LAST, title;
