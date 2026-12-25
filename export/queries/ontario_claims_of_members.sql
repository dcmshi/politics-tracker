-- What Ontario's legislature disclosed for its members' travel, meals and hospitality in one fiscal year: another
-- purse than the ministries'.
SELECT sum(amount) AS amount FROM core.expenses
WHERE source = 'legislatures.mpp_expenses' AND role = 'mpp' AND period_start BETWEEN $first AND $last;
