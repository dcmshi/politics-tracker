-- TEMP TABLE organization_of: every organization name in the records signals are made from.
-- organization_key is the organization's id, or the published name itself when it matches no
-- organization in the spending data (Toronto's purchasing cards and some of its divisions).
CREATE OR REPLACE TEMP TABLE organization_of AS
WITH published AS (
    SELECT level, organization AS published_name FROM core.spending
    UNION SELECT level, organization FROM core.contracts
    UNION SELECT level, organization FROM core.infrastructure_projects
    UNION SELECT level, organization FROM core.expenses WHERE source = 'toronto.pcards'
)
SELECT level, published_name, coalesce(n.organization_id, published_name) AS organization_key
FROM published LEFT JOIN core.organization_names n USING (level, published_name)
WHERE published_name IS NOT NULL;
