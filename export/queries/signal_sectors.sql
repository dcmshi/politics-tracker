-- The sector most of each organization's and each program's money is in.
WITH amounts AS (
    SELECT level, organization_id, NULL AS program, sector, sum(abs(amount)) AS amount FROM explore_spending
    WHERE source IN (SELECT unnest($organization_sources)) GROUP BY ALL
    UNION ALL
    SELECT level, organization_id, program, sector, sum(abs(amount)) AS amount FROM explore_spending
    WHERE source IN (SELECT unnest($program_sources)) AND program IS NOT NULL GROUP BY ALL
)
SELECT level, organization_id, program, arg_max(sector, (amount, sector)) AS sector FROM amounts GROUP BY ALL ORDER BY ALL;
