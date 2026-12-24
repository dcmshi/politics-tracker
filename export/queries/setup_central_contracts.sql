-- TEMP TABLE central_contracts: the central buying department's contracts, one row each, from the
-- CanadaBuys contract history. That list has a row for the award and one for every amendment.
--
-- * value: the publisher repeats the contract's total, amendments included, on each of its rows, so
--   one of them is the contract's value. Adding up rows would count it many times.
-- * award_date, method: later rows can restate the date or leave the method blank, so the earliest
--   date and the first method given are used. The award is amendment 000.
-- * method: as in core.contracts. A method the publisher adds later is not guessed at.
CREATE OR REPLACE TEMP TABLE central_contracts AS
WITH found AS (
    SELECT contract_number, min(contract_award_date) AS award_date, max(total_contract_value) AS value,
        arg_min(supplier_legal_name, amendment_number) AS supplier,
        arg_min(procurement_method, amendment_number) FILTER (procurement_method IS NOT NULL) AS published_method
    FROM raw.canadabuys_contract_history GROUP BY contract_number
)
SELECT *, make_date(year(award_date - INTERVAL 3 MONTH), 4, 1) AS year_start,
    CASE published_method
        WHEN 'Competitive - Open bidding' THEN 'competitive'
        WHEN 'Competitive - Traditional' THEN 'competitive'
        WHEN 'Competitive - Selective tendering' THEN 'competitive'
        WHEN 'Advance contract award notice' THEN 'advance_notice'
        WHEN 'Non-competitive' THEN 'non_competitive'
        ELSE 'unknown' END AS method
FROM found;
