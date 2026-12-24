-- TEMP TABLE salaries: the disclosure without names, with one label per sector. Older
-- years use capitals, "and" for "&", and "Ontario Public Service" for the ministries.
CREATE OR REPLACE TEMP TABLE salaries AS
SELECT year, employer, job_title, salary,
    CASE WHEN sector ILIKE '%power generation%' OR sector ILIKE 'hydro one%' THEN 'Hydro One and Ontario Power Generation'
         WHEN sector ILIKE 'ontario public service' OR sector ILIKE '%- ministries' THEN 'Ontario ministries'
         WHEN sector ILIKE 'seconded%' THEN 'Seconded to ministries'
         WHEN sector ILIKE '%judiciary' THEN 'Judiciary'
         WHEN sector ILIKE '%legislative%' THEN 'Legislative Assembly and offices'
         WHEN sector ILIKE 'municipalities%' THEN 'Municipalities and services'
         WHEN sector ILIKE 'hospitals%' THEN 'Hospitals and public health'
         WHEN sector ILIKE 'school boards' THEN 'School boards'
         WHEN sector ILIKE 'universities' THEN 'Universities'
         WHEN sector ILIKE 'colleges' THEN 'Colleges'
         WHEN sector ILIKE 'crown agencies' THEN 'Crown agencies'
         WHEN sector ILIKE 'other public sector%' THEN 'Other public sector employers'
         ELSE coalesce(sector, 'Not stated') END AS sector
FROM core.public_salaries;
