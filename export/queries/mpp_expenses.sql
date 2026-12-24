-- Travel, lodging, meal and hospitality claims per member of the Ontario legislature in one
-- fiscal year, for members who voted in the last 120 days of the newest session or claimed
-- in the newest quarter. Party leaders' staff are a separate role and left out. Members'
-- office budgets and staff pay are not published as data. Party and riding are the ones on
-- the member's newest ballot or claim; the Speaker rarely has a ballot.
WITH newest AS (
    SELECT max(vote_date) AS last_vote, max(session) AS session FROM votes WHERE level = 'ontario'
), sitting AS (
    SELECT b.person_name FROM core.vote_ballots b JOIN votes v USING (level, vote_id), newest n
    WHERE level = 'ontario' AND v.session = n.session AND v.vote_date >= n.last_vote - INTERVAL 120 DAY
    UNION
    SELECT person_name FROM core.expenses
    WHERE role = 'mpp' AND period_start BETWEEN $newest_quarter AND $newest_quarter + INTERVAL 3 MONTH
), affiliations AS (
    SELECT person_name, party, district, v.vote_date AS day
    FROM core.vote_ballots b JOIN votes v USING (level, vote_id) WHERE level = 'ontario'
    UNION ALL
    SELECT person_name, party, district, period_start FROM core.expenses WHERE role = 'mpp'
), latest AS (
    SELECT person_name, arg_max(party, (day, party)) AS party, arg_max(district, (day, district)) AS district
    FROM affiliations WHERE party IS NOT NULL GROUP BY person_name
)
SELECT s.person_name AS name, any_value(l.party) AS party, any_value(l.district) AS district,
    sum(amount) FILTER (category = 'travel') AS travel,
    sum(amount) FILTER (category = 'hospitality') AS hospitality, sum(amount) AS total
FROM sitting s LEFT JOIN latest l ON l.person_name = s.person_name LEFT JOIN core.expenses e
    ON e.person_name = s.person_name AND e.role = 'mpp' AND e.period_start BETWEEN $first AND $last
GROUP BY s.person_name ORDER BY total DESC NULLS LAST, name;
