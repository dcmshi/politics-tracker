-- TEMP VIEW dated_votes: core.votes, with every column that says when a vote was held. {absent} stands in
-- for those a database loaded before they were added does not have.
CREATE OR REPLACE TEMP VIEW dated_votes AS SELECT v.*{absent} FROM core.votes v;
