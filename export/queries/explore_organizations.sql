SELECT organization_id, name, kind FROM core.organizations WHERE level = $level ORDER BY organization_id;
