-- TEMP TABLE projects: each government's list, cleaned and ranked by cost within that government.
-- cost_place counts every project; map_place only those with a location in Canada.
-- named_elsewhere: another government lists a project of the same name in the same municipality,
-- ignoring capitals and punctuation. One project may name several municipalities ("Barrie; Brampton").
CREATE OR REPLACE TEMP TABLE projects AS
WITH cleaned AS (
    SELECT * EXCLUDE (title, latitude, longitude, province), row_number() OVER () AS row_id,
        coalesce(title, 'Untitled project') AS title, upper(province) AS province,
        coalesce(latitude BETWEEN 41 AND 84 AND longitude BETWEEN -142 AND -52, false) AS located,
        CASE WHEN located THEN round(latitude, 5) END AS latitude,
        CASE WHEN located THEN round(longitude, 5) END AS longitude,
        nullif(trim(regexp_replace(lower(strip_accents(title)), '[^a-z0-9]+', ' ', 'g')), '') AS name_key
    FROM core.infrastructure_projects
), places AS (
    SELECT row_id, level, name_key,
        trim(regexp_replace(lower(strip_accents(unnest(string_split(municipality, ';')))), '[^a-z0-9]+', ' ', 'g')) AS place_key
    FROM cleaned WHERE name_key IS NOT NULL
), shared AS (
    SELECT DISTINCT a.row_id FROM places a JOIN places b USING (name_key, place_key)
    WHERE a.level <> b.level AND place_key <> ''
), ordered AS (
    SELECT *, row_id IN (SELECT row_id FROM shared) AS named_elsewhere,
        row_number() OVER (PARTITION BY level ORDER BY total_cost DESC NULLS LAST, title, municipality, project_id,
            category, status, end_date, latitude, longitude, start_date, program, recipient) AS cost_place
    FROM cleaned
)
SELECT * EXCLUDE (row_id, name_key), sum(located::INTEGER) OVER (PARTITION BY level ORDER BY cost_place) AS map_place
FROM ordered;
