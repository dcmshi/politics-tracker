-- One published series of counts, by period: positions, people or cases. A row marked is_total holds others.
SELECT fiscal_year, period_start, organization, item, detail, unit, is_total, sum(value) AS value
FROM core.counts WHERE source = $source
GROUP BY ALL ORDER BY period_start, organization, is_total, item, detail, unit;
