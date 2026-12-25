-- What each government gave one municipality for transit in a year, in all and per resident. The
-- provincial and federal grants are those the municipality counted as income in the year, not the
-- ones announced. "City and other income" is what is left of running costs after fares and grants for
-- running costs: the municipality's own part, and what transit earned from advertising and rent,
-- which the return does not give apart. What the municipality paid for new vehicles and tracks itself is not in the return
-- by service, so there is no such figure for building.
-- In some years the return leaves the Province's gas tax money out of the grants for transit
-- and gives it only on a line of its own (gas_tax_*). The municipality's part would then look too
-- large, so only years whose grants are at least the gas tax money are used.
WITH y AS (
    SELECT t.*, p.value AS residents,
        expenses + coalesce(accessible_expenses, 0) - coalesce(amortization, 0) - coalesce(accessible_amortization, 0)
            - coalesce(interest, 0) - fares_and_fees - coalesce(accessible_fares_and_fees, 0) AS net_cost
    FROM raw.ontario_municipal_transit t LEFT JOIN core.reference_series p
        ON p.series = 'population' AND p.geography = $people_place AND p.period_date = make_date(t.year, 7, 1)
    WHERE municipality_id = $municipality_id
        AND ontario_operating_grants >= gas_tax_operating AND ontario_capital_grants >= gas_tax_capital
), given AS (
    SELECT year, residents, 'ontario' AS payer, 'operating' AS purpose, coalesce(ontario_operating_grants, 0) AS amount FROM y
    UNION ALL SELECT year, residents, 'federal', 'operating', coalesce(canada_operating_grants, 0) FROM y
    UNION ALL SELECT year, residents, 'city_and_other_income', 'operating', net_cost - coalesce(ontario_operating_grants, 0)
        - coalesce(canada_operating_grants, 0) - coalesce(municipal_operating_grants, 0) FROM y
    UNION ALL SELECT year, residents, 'ontario', 'capital', coalesce(ontario_capital_grants, 0) FROM y
    UNION ALL SELECT year, residents, 'federal', 'capital', coalesce(canada_capital_grants, 0) FROM y
)
SELECT year, payer, purpose, amount, amount / nullif(residents, 0) AS per_resident
FROM given ORDER BY year, purpose, payer;
