-- TEMP VIEWs named_contracts, named_grants and named_payments: the core tables with, for each name that is
-- not there, the reason in <column>_name_kind (see ingest/names.py). It is never NULL without a name: one the
-- source left empty is "blank". {contracts}, {grants} and {payments} stand in for columns that a database
-- loaded before they were added does not have.
-- A grant's program has program_name_kind the same way. program_from is "description" where the publisher left the
-- program blank and ingest read it from the description.
-- TEMP MACRO name_label(kind): the words for it, from NAME_KINDS in export/config.py.
-- TEMP MACRO plain_case(name): "St Joseph'S" as "St Joseph's". Some lists were put in title case by a program
-- that takes the letter after an apostrophe for the start of a word. Nothing else in a name is changed.
CREATE OR REPLACE TEMP MACRO name_label(kind) AS CASE kind {labels} END;
CREATE OR REPLACE TEMP MACRO plain_case(name) AS regexp_replace(name, '([a-z][''’])S\b', '\1s', 'g');

CREATE OR REPLACE TEMP VIEW named_contracts AS
SELECT * REPLACE (
    plain_case(vendor) AS vendor,
    CASE WHEN vendor IS NULL THEN coalesce(vendor_name_kind, 'blank') END AS vendor_name_kind,
    CASE WHEN organization IS NULL THEN coalesce(organization_name_kind, 'blank') END AS organization_name_kind)
FROM (SELECT *{contracts} FROM core.contracts);

CREATE OR REPLACE TEMP VIEW named_grants AS
SELECT * REPLACE (plain_case(recipient) AS recipient,
    CASE WHEN recipient IS NULL THEN coalesce(recipient_name_kind, 'blank') END AS recipient_name_kind),
    CASE WHEN program IS NULL THEN 'blank' END AS program_name_kind
FROM (SELECT *{grants} FROM core.grants);

CREATE OR REPLACE TEMP VIEW named_payments AS
SELECT * REPLACE (plain_case(payee) AS payee,
    CASE WHEN payee IS NULL THEN coalesce(payee_name_kind, 'blank') END AS payee_name_kind)
FROM (SELECT *{payments} FROM core.payments);
