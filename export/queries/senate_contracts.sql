-- Contracts of the Senate Administration and of senators' offices, each once: a contract is listed again in
-- every quarter it is changed, so the newest listing is kept. Values, not amounts paid.
WITH published AS (
    SELECT NULL AS office, subject, vendor, contract_period, original_value, current_value, period_start FROM {administration}
    UNION ALL
    SELECT person_name, purpose, provider, contract_period, original_contract_value, current_contract_value,
        make_date(left(quarter, 4)::INTEGER, right(quarter, 1)::INTEGER * 3 - 2, 1)
    FROM {senate} WHERE kind = 'contract' AND person_group IN ('Senators', 'HouseOfficers')
)
SELECT *, count(*) OVER () AS total_rows
FROM published
-- A longer period is a change of the same contract; it starts on the same day.
QUALIFY row_number() OVER (
    PARTITION BY office, subject, vendor, original_value, split_part(contract_period, ' to ', 1)
    ORDER BY period_start DESC, current_value DESC) = 1
ORDER BY current_value DESC NULLS LAST, vendor, subject, office, period_start DESC;
