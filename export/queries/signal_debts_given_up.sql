-- Organizations that wrote off, forgave, remitted or waived at least $given_up_times what they did in their usual
-- year, and at least $min_given_up: one row per year, kind and law. The usual year is the middle one of all the other
-- years with an entry, of which there must be $min_other_years. Tested over the newest $given_up_window years.
WITH published AS (
    SELECT level, organization, period_start AS year_start, item, detail, amount FROM core.finances WHERE source = $source
), entries AS (  -- an organization under all its names, and a fund with the department it belongs to
    SELECT p.level, coalesce(whole.organization_id, part.organization_id, p.organization) AS organization_id, p.year_start, p.item,
        -- "Other (Provide details)" is the form's own wording, with nothing filled in.
        CASE WHEN p.detail NOT LIKE 'Other (Provide%' THEN p.detail END AS law, sum(p.amount) AS amount
    FROM published p
    LEFT JOIN core.organization_names whole ON whole.level = p.level AND whole.published_name = p.organization
    LEFT JOIN core.organization_names part ON part.level = p.level AND part.published_name = split_part(p.organization, ' - ', 1)
    GROUP BY ALL
), years AS (
    SELECT level, organization_id, year_start, sum(amount) AS total FROM entries GROUP BY ALL
), usual AS (
    SELECT y.level, y.organization_id, y.year_start, y.total, median(o.total) AS usual, count(o.total) AS other_years
    FROM years y JOIN years o ON o.level = y.level AND o.organization_id = y.organization_id AND o.year_start <> y.year_start
    WHERE y.year_start > (SELECT max(year_start) FROM years) - to_years($given_up_window::INTEGER)
    GROUP BY ALL
)
SELECT level, organization_id, NULL AS program, year_start, NULL AS award_year_start, total / usual AS metric, e.amount,
    usual AS base_amount, NULL AS count, NULL AS base_count,
    CASE e.item WHEN 'Write-off' THEN 'Written off' WHEN 'Forgiveness' THEN 'Forgiven' WHEN 'Remission' THEN 'Remitted by the government'
        WHEN 'Waiver' THEN 'Waived' ELSE e.item END AS case_name,
    e.law AS case_detail, e.item || coalesce(e.law, '') AS case_id
FROM usual u JOIN entries e USING (level, organization_id, year_start)
WHERE other_years >= $min_other_years AND usual > 0 AND total >= $min_given_up AND total >= $given_up_times * usual AND e.amount <> 0
ORDER BY ALL;
