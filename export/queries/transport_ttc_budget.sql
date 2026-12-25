-- One organization's approved operating budget by year ($organization is a pattern: the TTC is two lines,
-- its regular service and Wheel-Trans). Gross: before fares and grants.
SELECT make_date(year(period_start), 1, 1) AS year_start, sum(amount) AS budget
FROM core.spending
WHERE source = 'toronto.operating_budget' AND measure = 'budget' AND grain = 'year' AND organization ILIKE $organization
GROUP BY ALL ORDER BY year_start;
