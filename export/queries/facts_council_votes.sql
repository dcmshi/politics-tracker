-- How many of the City's votes give no date.
SELECT count(*) FILTER (vote_date IS NULL) / nullif(count(*), 0) AS undated FROM core.votes WHERE source = 'toronto.council_votes';
