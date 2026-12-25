-- Finished federal projects for transit, roads and rail: months between the planned and the actual
-- end of construction. The planned date is the newest one published, which can have been moved
-- during the work (the median gap is zero), so delays are a lower limit. A project with no actual or planned end is left out.
SELECT project_id, title, category, recipient, province, forecast_end, actual_end, total_eligible_cost, federal_contribution,
    datediff('month', forecast_end, actual_end) AS months_late,
    datediff('month', forecast_end, actual_end) >= $months_late AS is_late
FROM raw.federal_infrastructure_projects
WHERE category IN ('Public Transit', 'Highways and Roads', 'Shortline Rail', 'Active Transportation')
    AND actual_end IS NOT NULL AND forecast_end IS NOT NULL
ORDER BY months_late DESC, project_id;
