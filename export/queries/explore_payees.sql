-- Who one source of payments says was paid, per organization, year and program: the program's
-- total, what of it went to payees too small to be named, and the largest named payees.
-- * program_id: the same words whatever their case and punctuation, as export.common.slug makes it.
-- * year_payees: different named payees of the organization in the year, in any program.
WITH paid AS (
    SELECT n.organization_id, p.period_start AS year_start, coalesce(p.program, 'Not stated') AS program,
        trim(regexp_replace(lower(coalesce(p.program, 'Not stated')), '[^\p{L}\p{N}_]+', '-', 'g'), '-_') AS program_id,
        coalesce(p.payee, 'Not stated') AS payee, coalesce(p.payee, '') ILIKE 'accounts under%' AS is_unnamed, p.amount
    FROM core.payments p JOIN core.organization_names n ON n.level = p.level AND n.published_name = p.organization
    WHERE p.source = $source AND n.organization_id IS NOT NULL
), payees AS (
    SELECT organization_id, year_start, program_id, max(program) AS program, payee, is_unnamed, sum(amount) AS amount
    FROM paid GROUP BY ALL
), ranked AS (
    SELECT *, row_number() OVER (PARTITION BY organization_id, year_start, program_id, is_unnamed
            ORDER BY amount DESC, payee) AS place
    FROM payees
), years AS (
    SELECT organization_id, year_start, count(DISTINCT payee) FILTER (NOT is_unnamed) AS year_payees FROM payees GROUP BY ALL
)
SELECT r.organization_id, r.year_start, r.program_id, max(r.program) AS program, any_value(y.year_payees) AS year_payees,
    sum(r.amount) AS amount, sum(r.amount) FILTER (r.is_unnamed) AS unnamed, count(*) FILTER (NOT r.is_unnamed) AS payee_count,
    coalesce(list([r.payee, r.amount::VARCHAR] ORDER BY r.place) FILTER (NOT r.is_unnamed AND r.place <= $shown), []) AS payees
FROM ranked r JOIN years y USING (organization_id, year_start)
GROUP BY ALL ORDER BY r.organization_id, r.year_start, amount DESC, r.program_id;
