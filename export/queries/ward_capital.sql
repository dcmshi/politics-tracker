-- Toronto's newest ten-year capital plan by ward ('CW' is city-wide).
SELECT plan_year, ward_number, sum(ten_year_total::DECIMAL(18, 2)) AS amount
FROM raw.toronto_capital_by_ward
WHERE plan_year = (SELECT max(plan_year) FROM raw.toronto_capital_by_ward)
GROUP BY ALL ORDER BY ward_number;
