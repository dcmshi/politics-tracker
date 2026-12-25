-- How the City's votes that are published without a date got one: see load_council_votes in ingest/toronto.py.
-- guess_right: of the votes that have a published date, how many were held at the meeting the rule for
-- likely dates would have named. meetings is raw.toronto_item_meetings, or an empty stand-in.
WITH votes AS (
    SELECT * FROM dated_votes WHERE source = 'toronto.council_votes'
), checked AS (
    SELECT v.vote_date BETWEEN m.first_day AND m.last_day AS is_right
    FROM votes v JOIN {vote_details} d USING (vote_id)
    JOIN {meetings} m ON (m.term, m.body, m.agenda_item) = (v.session, v.body, d.agenda_item)
    WHERE v.vote_date IS NOT NULL AND v.date_found_by IS NULL AND m.basis = 'next_council_meeting'
)
SELECT count(*) AS votes, count(*) FILTER (vote_date IS NULL OR date_found_by IS NOT NULL) AS undated,
    count(*) FILTER (date_found_by = 'meeting') AS by_meeting, count(likely_date) AS likely,
    (SELECT count(*) FILTER (is_right) / nullif(count(*), 0) FROM checked) AS guess_right
FROM votes;
