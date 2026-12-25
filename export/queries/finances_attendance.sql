-- How many sessions each member of Toronto council attended, of those listed for the member, by term.
-- City Council and committees are told apart, because members sit on different numbers of committees.
SELECT term, person_name, body = 'City Council' AS is_council, count(*) AS sessions,
    count(*) FILTER (present) AS attended, min(session_date) AS first_day, max(session_date) AS last_day
FROM core.attendance WHERE present IS NOT NULL
GROUP BY ALL ORDER BY term, person_name, is_council;
