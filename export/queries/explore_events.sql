-- Mergers, splits and years that do not compare, per organization.
SELECT organization_id, kind, fiscal_year, other_organization_id, note FROM core.organization_events
WHERE level = $level ORDER BY organization_id, kind, fiscal_year, other_organization_id;
