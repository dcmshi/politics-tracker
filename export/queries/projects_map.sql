-- Projects the map can draw: the costliest with a location. The $limit rows are shared evenly
-- between the governments that publish locations.
SELECT level, title, category, municipality, status, latitude, longitude, total_cost
FROM projects
WHERE located AND map_place <= $limit // nullif((SELECT count(DISTINCT level) FROM projects WHERE located), 0)
ORDER BY level, map_place;
