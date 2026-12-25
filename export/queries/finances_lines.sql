-- The lines of one published statement, by period: revenue, debt, reserves, taxes owed and the like.
-- One source and one statement at a time, because no two can be added or compared. The parts add up
-- to the lines marked is_total. An estimate or plan is told apart by "measure".
SELECT fiscal_year, period_start, period_end, organization, statement, item, detail, kind, measure, is_total, sum(amount) AS amount
FROM core.finances
WHERE source = $source AND ($statement IS NULL OR statement = $statement)
GROUP BY ALL
ORDER BY period_start, organization, is_total, item, detail, measure;
