-- TEMP TABLE approved_money: what each federal organization could spend and did, for every vote and statutory
-- item of GC InfoBase. The same dollars as measures authority and actual of federal.infobase_org, which add
-- them up. {votes} is raw.infobase_votes, or an empty stand-in when it is not loaded.
-- An item with nothing spent has a blank there, which counts as nothing in the year's total, and so here.
-- "FY 2011-12" and "FY 2011-2012" both start the year at character 4.
CREATE OR REPLACE TEMP TABLE approved_money AS
SELECT trim(org_name) AS organization, make_date(CAST(substr(fy_ef, 4, 4) AS INTEGER), 4, 1) AS year_start,
    trim(description) AS item, trim(vote_and_statutory) = 'S' AS is_statutory,
    coalesce(sum(authorities), 0)::DECIMAL(18, 2) AS approved, coalesce(sum(expenditures), 0)::DECIMAL(18, 2) AS spent
FROM {votes} GROUP BY ALL;
