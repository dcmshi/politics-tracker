-- Who one source of payments says was paid, per organization, year and program: the program's
-- total, what of it went to payees too small to be named, what to payees without a name, by the reason
-- (not_named: {reason: dollars}, see setup_named.sql), and the largest named payees.
-- * program_id: the same words whatever their case and punctuation, as export.common.slug makes it.
-- * year_payees: different named payees of the organization in the year, in any program.
WITH paid AS (
    SELECT n.organization_id, p.period_start AS year_start, coalesce(p.program, 'Not stated') AS program,
        trim(regexp_replace(lower(coalesce(p.program, 'Not stated')), '[^\p{L}\p{N}_]+', '-', 'g'), '-_') AS program_id,
        p.payee, coalesce(p.payee, '') ILIKE 'accounts under%' AS is_unnamed, p.payee_name_kind AS kind, p.amount
    FROM named_payments p JOIN core.organization_names n ON n.level = p.level AND n.published_name = p.organization
    WHERE p.source = $source AND n.organization_id IS NOT NULL
), payees AS (
    SELECT organization_id, year_start, program_id, max(program) AS program, payee, is_unnamed, kind, sum(amount) AS amount
    FROM paid GROUP BY ALL
), ranked AS (
    SELECT *, NOT is_unnamed AND kind IS NULL AS is_named,
        row_number() OVER (PARTITION BY organization_id, year_start, program_id, is_unnamed, kind
            ORDER BY amount DESC, payee) AS place
    FROM payees
), years AS (
    SELECT organization_id, year_start, count(DISTINCT payee) FILTER (is_named) AS year_payees FROM ranked GROUP BY ALL
)
SELECT r.organization_id, r.year_start, r.program_id, max(r.program) AS program, any_value(y.year_payees) AS year_payees,
    sum(r.amount) AS amount, sum(r.amount) FILTER (r.is_unnamed) AS unnamed,
    coalesce(list([r.kind, r.amount::VARCHAR] ORDER BY r.kind) FILTER (r.kind IS NOT NULL), []) AS not_named,
    count(*) FILTER (r.is_named) AS payee_count,
    coalesce(list([r.payee, r.amount::VARCHAR] ORDER BY r.place) FILTER (r.is_named AND r.place <= $shown), []) AS payees
FROM ranked r JOIN years y USING (organization_id, year_start)
GROUP BY ALL ORDER BY r.organization_id, r.year_start, amount DESC, r.program_id;
