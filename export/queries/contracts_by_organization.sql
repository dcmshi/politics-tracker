-- Per organization over the period: value, non-competitive share, how much of the value
-- the three largest vendors hold, and growth after award.
-- * Shares leave out contracts with no stated method. Advance notices are a share of their own.
-- * What the largest vendors hold is a share of the contracts that name a vendor.
-- * Growth covers only contracts that publish a value at award (Toronto's do not track later changes).
-- Toronto divisions were renamed over time and appear under each name. Divisions whose name the City withholds are
-- one row; contracts without any division are left out.
WITH scope AS (
    SELECT * REPLACE (coalesce(organization, name_label(organization_name_kind)) AS organization) FROM contracts
    WHERE year_start BETWEEN CASE WHEN level = 'toronto' THEN $first_toronto ELSE $first END
                         AND CASE WHEN level = 'toronto' THEN $last_toronto ELSE $last END
      AND (organization IS NOT NULL OR organization_name_kind = 'withheld')
), vendor_totals AS (
    SELECT level, organization, vendor_key, mode(vendor_name ORDER BY vendor_name) AS vendor, sum(value) AS vendor_value
    FROM scope WHERE value > 0 AND vendor_key <> '' GROUP BY level, organization, vendor_key
), vendors AS (
    SELECT *, row_number() OVER (PARTITION BY level, organization ORDER BY vendor_value DESC, vendor_key) AS place
    FROM vendor_totals
), top AS (
    SELECT level, organization, sum(vendor_value) FILTER (place <= 3) AS top3, sum(vendor_value) AS total,
        any_value(vendor) FILTER (place = 1) AS top_vendor, count(*) AS vendor_count
    FROM vendors GROUP BY level, organization
)
SELECT s.level, any_value(s.organization) FILTER (organization_name_kind IS NULL) AS organization,
    any_value(organization_name_kind) AS organization_name_kind, count(*) AS contracts, coalesce(sum(s.value), 0) AS value,
    sum(s.value) FILTER (procurement_method = 'non_competitive')
        / nullif(sum(s.value) FILTER (procurement_method <> 'unknown'), 0) AS nc_value,
    count(*) FILTER (procurement_method = 'non_competitive')
        / nullif(count(*) FILTER (procurement_method <> 'unknown'), 0) AS nc_count,
    coalesce(sum(s.value) FILTER (procurement_method = 'advance_notice'), 0)
        / nullif(sum(s.value) FILTER (procurement_method <> 'unknown'), 0) AS notice_value,
    any_value(t.top3) / nullif(any_value(t.total), 0) AS top3_share,
    any_value(t.top_vendor) AS top_vendor, any_value(t.vendor_count) AS vendor_count,
    CASE WHEN s.level = 'federal' THEN
        sum(s.value - original_value) FILTER (original_value > 0)
            / nullif(sum(original_value) FILTER (original_value > 0), 0) END AS growth,
    count(*) FILTER (original_value > 0) AS growth_contracts
FROM scope s LEFT JOIN top t USING (level, organization)
GROUP BY s.level, s.organization ORDER BY value DESC, s.level, s.organization;
