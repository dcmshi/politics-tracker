-- Where Ontario's money came from, per fiscal year (StatCan 10-10-0017, accrual basis).
-- * grants are transfers from other governments, nearly all federal.
-- * StatCan's by-function spending leaves out depreciation, so it equals expense minus
--   "consumption of fixed capital"; the shortfall is the gross operating balance.
SELECT ref_year,
    max(amount) FILTER (line = 'Revenue [1]') AS revenue,
    max(amount) FILTER (line = 'Grants from general government units [133, 134]') AS grants,
    max(amount) FILTER (line = 'Gross operating balance') AS balance
FROM raw.statcan_provincial_finance WHERE kind = 'flow'
GROUP BY ref_year ORDER BY ref_year;
