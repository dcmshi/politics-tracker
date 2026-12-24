-- Each government's costliest projects, at most $limit each, so no list crowds out another.
SELECT level, project_id, title, category, program, municipality, province, recipient, located, status,
    start_date, end_date, total_cost, government_contribution
FROM projects WHERE cost_place <= $limit ORDER BY level, cost_place;
