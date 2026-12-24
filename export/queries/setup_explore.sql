-- TEMP VIEW explore_spending: yearly spending rows with a stable organization id. The
-- program_objects rows are GC InfoBase's programs by type of spending, the same dollars as
-- federal.infobase_program. Always filter on ONE source and ONE measure.
CREATE OR REPLACE TEMP VIEW explore_spending AS
SELECT s.level, s.source, s.measure, s.fiscal_year, s.period_start AS year_start, n.organization_id,
    s.organization, s.program, s.category, coalesce(s.sector, 'Other') AS sector, s.amount
FROM core.spending s JOIN core.organization_names n ON n.level = s.level AND n.published_name = s.organization
WHERE s.grain = 'year' AND n.organization_id IS NOT NULL
UNION ALL BY NAME
SELECT p.level, 'federal.program_objects' AS source, 'actual' AS measure, p.fiscal_year, p.period_start AS year_start,
    n.organization_id, p.organization, p.program, p.category, 'Other' AS sector, p.amount
FROM core.program_objects p JOIN core.organization_names n ON n.level = p.level AND n.published_name = p.organization
WHERE n.organization_id IS NOT NULL;
