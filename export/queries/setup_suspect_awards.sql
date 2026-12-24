-- TEMP TABLE suspect_awards: Toronto amounts about 100 times the size expected for the
-- job, probably missing a decimal point (600634255 for 6,006,342.55). They are kept out
-- of every total and ranking and named in a data note instead.
CREATE OR REPLACE TEMP TABLE suspect_awards AS
SELECT * FROM (VALUES
    ('1312016000', 'Furfari Paving Co. Ltd.', 2016, 600634255.0),
    ('Notice22019', 'Pave-Tar Construction Ltd.', 2019, 270287697.0),
    ('3920190000', 'Rabcon Contractors Ltd.', 2019, 293099000.0)
) AS t(contract_id, vendor, year, value);
