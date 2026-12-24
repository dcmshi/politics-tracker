-- The newest edition of the quarterly finances: what each ministry planned to spend in the year
-- under way and what it is now expected to spend, in dollars.
SELECT fiscal_year, quarter, organization, plan * 1e6 AS plan, outlook * 1e6 AS outlook
FROM raw.ontario_quarterly_finances
QUALIFY (fiscal_year, quarter) = max((fiscal_year, quarter)) OVER ()
ORDER BY outlook DESC, organization;
