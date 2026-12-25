-- TEMP TABLE votes: every recorded vote, with is_spending marking votes that decide a
-- budget, tax or spending measure itself.
-- * House of Commons: estimates and interim supply, ways and means motions, budgetary policy,
--   appropriation bills, and bills that implement a budget or economic statement (matched on
--   the bill's titles). Votes on amendments, time limits and sending a bill back are left
--   out: a "yes" there is often a vote against the measure.
--   The same words are used for Ontario's legislature, plus its supply and budget measures acts.
-- * City Council: adopting an item (not amending it) whose title names the operating or
--   capital budget or property tax rates.
CREATE OR REPLACE TEMP TABLE votes AS
SELECT v.*, d.agenda_item, d.agenda_year,
    CASE WHEN v.level IN ('federal', 'ontario') THEN
        NOT regexp_matches(v.subject, 'amendment\)|allocation for|allocation of time|recommittal|previous question|closure', 'i')
        AND (regexp_matches(v.subject, '^concurrence in .*(estimates|interim supply)|^ways and means motion|^budgetary policy|approves in general the budgetary policy', 'i')
             OR regexp_matches(concat_ws(' ', b.title, v.subject),
                    'appropriation act|supply act|budget measures act|sums? of money|budget implementation|implement budget measures|authorize the expenditure|provisions of the (budget|fall economic|economic)|economic statement', 'i')
                AND regexp_matches(v.subject, 'reading|concurrence at report stage', 'i'))
    ELSE
        coalesce(d.motion_type, '') ILIKE 'adopt item%'
        AND regexp_matches(v.subject, '^20\d\d (operating|capital)( and (operating|capital))? budgets?( |$)|^budget implementation|^20\d\d property tax rates', 'i')
    END AS is_spending
FROM dated_votes v
LEFT JOIN core.bills b ON b.level = v.level AND v.level <> 'toronto' AND b.bill_id = v.session || '/' || v.bill_number
LEFT JOIN {vote_details} d ON d.vote_id = v.vote_id AND v.level = 'toronto';
