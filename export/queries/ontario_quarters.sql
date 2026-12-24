-- Ontario spending per quarter (FAO Expenditure Monitor), all ministries plus interest.
SELECT period_start, sum(amount) AS amount
FROM core.spending
WHERE source = 'ontario.fao_spending' AND grain = 'quarter' AND measure = 'actual'
GROUP BY period_start ORDER BY period_start;
