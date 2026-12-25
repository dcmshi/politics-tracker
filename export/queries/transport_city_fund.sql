-- The Canada Community-Building Fund for one city: what Ottawa sets aside for each fiscal year, and what the city's
-- return counts as income from it in the calendar year that starts three months earlier. Line 4099 of schedule 10 was the
-- whole of it until line 4299 was added for that.
SELECT left(f.fiscal_year, 4)::INTEGER AS year, f.amount AS set_aside, r.amount AS counted
FROM raw.community_building_fund f LEFT JOIN (
    SELECT year, coalesce(max(amount) FILTER (line = '4299'), max(amount) FILTER (line = '4099')) AS amount
    FROM raw.fir_municipalities JOIN raw.fir_municipality_names n USING (year, municipality_code)
    WHERE n.municipality = $place || ' C' AND schedule = '10X' AND line IN ('4099', '4299') AND col = '01' GROUP BY year
) r ON r.year = left(f.fiscal_year, 4)::INTEGER
WHERE f.province = 'Ontario' AND f.place = $place AND f.recipient_type = 'City'
ORDER BY year;
