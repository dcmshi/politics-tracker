-- Metrolinx: Ontario's operating subsidy, and trips and fares, by complete fiscal year. The subsidy
-- is from the Financial Accountability Office and the trips from Statistics Canada. The subsidy also
-- pays for work that carries no riders of its own, such as the fare card and lines being readied, so
-- the figure per trip is an upper limit for GO and the airport train.
WITH activity AS (
    SELECT make_date(year(month - INTERVAL 3 MONTH), 4, 1) AS year_start, sum(trips) AS trips, sum(fare_revenue) AS fares
    FROM raw.transit_monthly WHERE table_id = '23-10-0307' AND agency ILIKE 'Metrolinx%'
    GROUP BY ALL HAVING count(trips) = 12 AND count(fare_revenue) = 12
), subsidy AS (
    SELECT make_date(year(period_start - INTERVAL 3 MONTH), 4, 1) AS year_start, sum(amount) AS subsidy
    FROM core.spending
    WHERE source = 'ontario.fao_spending' AND measure = 'actual' AND program = 'Metrolinx Operating Subsidies'
    GROUP BY ALL HAVING max(period_end) = make_date(year(min(period_start) - INTERVAL 3 MONTH) + 1, 3, 31)
)
SELECT year_start, trips, fares, subsidy, fares / nullif(trips, 0) AS fares_per_trip,
    subsidy / nullif(trips, 0) AS subsidy_per_trip, fares / nullif(fares + subsidy, 0) AS share_from_fares
FROM activity JOIN subsidy USING (year_start) ORDER BY year_start;
