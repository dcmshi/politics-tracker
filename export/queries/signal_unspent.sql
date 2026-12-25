-- Organizations that left a large part of the money approved by year end unspent: one row per year and
-- approved item, the vote or law the money comes from, so the site can say where it was left. The items of a
-- year add up to what the organization left. A year of negative spending is left out, as in
-- signal_plan_gap.sql: revenue was above costs, which is not money unspent.
WITH flagged AS (
    SELECT a.level, n.organization_key AS organization_id, a.year_start,
        1 - sum(a.actual) / sum(a.budget) AS metric, sum(a.budget) - sum(a.actual) AS amount, sum(a.budget) AS base_amount
    FROM annual_spending a JOIN organization_of n ON n.level = a.level AND n.published_name = a.organization
    WHERE a.source = $source AND a.is_complete AND a.budget_measure = 'authority'
      AND NOT EXISTS (SELECT 1 FROM core.signal_exclusions e
                      WHERE e.level = a.level AND e.organization = a.organization AND e.program IS NULL)
    GROUP BY ALL
    HAVING sum(a.budget) >= $min_authority AND sum(a.actual) >= 0 AND 1 - sum(a.actual) / sum(a.budget) >= $lapsed_department
), items AS (
    SELECT n.organization_key AS organization_id, m.year_start, m.item, bool_or(m.is_statutory) AS is_statutory,
        sum(m.approved) - sum(m.spent) AS amount
    FROM approved_money m JOIN organization_of n ON n.level = 'federal' AND n.published_name = m.organization
    GROUP BY ALL HAVING sum(m.approved) <> sum(m.spent)
), matched AS (  -- only where the items add up to the year's figure
    SELECT organization_id, year_start FROM flagged f JOIN items i USING (organization_id, year_start)
    WHERE f.level = 'federal' GROUP BY ALL HAVING abs(sum(i.amount) - any_value(f.amount)) < 1
)
SELECT f.level, organization_id, NULL AS program, year_start, NULL AS award_year_start, f.metric,
    coalesce(i.amount, f.amount) AS amount, f.base_amount, NULL AS count, NULL AS base_count, i.item AS case_name,
    -- What the fund may still spend is published only as this one amount, with no word on what is in it.
    CASE WHEN i.item ILIKE '%revolving fund%' THEN 'A fund that keeps what it earns: the approved amount appears to include money built up in earlier years'
         WHEN i.is_statutory THEN 'Set by a law, not by a yearly vote'
         WHEN i.item IS NOT NULL THEN 'Voted by Parliament for the year' END AS case_detail,
    lower(i.item) AS case_id
FROM flagged f LEFT JOIN (SELECT * FROM items SEMI JOIN matched USING (organization_id, year_start)) i USING (organization_id, year_start)
ORDER BY ALL;
