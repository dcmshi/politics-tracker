-- Standard tables every source is loaded into. Amounts are Canadian dollars
-- (not thousands or millions), stored as exact cents so that a sum does not
-- depend on the order of the rows. "level" is federal | ontario | toronto.
-- There are no primary keys: one on contracts made a reload 40 times slower.
-- Every row keeps "source" (which loader wrote it) and "source_file".

CREATE SCHEMA IF NOT EXISTS raw;   -- source files as published, one table each
CREATE SCHEMA IF NOT EXISTS core;  -- standard tables below
-- Data whose publisher has not agreed to its reuse: both kinds of table, for the owner's analysis.
-- The export refuses to read it. What belongs here is decided in sources.yaml (`held: true`).
CREATE SCHEMA IF NOT EXISTS held;

-- Money planned or spent by a government body in a period.
CREATE TABLE IF NOT EXISTS core.spending (
    level         VARCHAR NOT NULL CHECK (level IN ('federal', 'ontario', 'toronto')),
    source        VARCHAR NOT NULL,
    fiscal_year   VARCHAR,          -- label as published, e.g. '2024-25' or '2025'
    period_start  DATE NOT NULL,
    period_end    DATE NOT NULL,
    grain         VARCHAR NOT NULL CHECK (grain IN ('month', 'quarter', 'year')),
    organization  VARCHAR,          -- department, ministry, city division
    program       VARCHAR,
    category      VARCHAR,          -- expense type, e.g. salaries, transfers
    sector        VARCHAR,          -- filled from core.sector_map after loading
    measure       VARCHAR NOT NULL CHECK (measure IN ('actual', 'budget', 'planned', 'authority', 'revenue')),
    amount        DECIMAL(18, 2),
    source_file   VARCHAR
);

CREATE TABLE IF NOT EXISTS core.contracts (
    level              VARCHAR NOT NULL,
    source             VARCHAR NOT NULL,
    contract_id        VARCHAR,
    organization       VARCHAR,
    vendor             VARCHAR,
    -- Why there is no name (ingest/names.py): withheld | blank | category | many.
    -- NULL where there is one.
    organization_name_kind VARCHAR,
    vendor_name_kind   VARCHAR,
    description        VARCHAR,
    contract_date      DATE,
    start_date         DATE,
    end_date           DATE,
    value              DECIMAL(18, 2),   -- current total value
    original_value     DECIMAL(18, 2),
    amendment_value    DECIMAL(18, 2),
    -- advance_notice: a supplier was named in advance and others could object before the award.
    procurement_method VARCHAR CHECK (procurement_method IN ('competitive', 'advance_notice', 'non_competitive', 'unknown')),
    method_detail      VARCHAR,  -- the publisher's own wording or code
    number_of_bids     INTEGER,
    commodity_type     VARCHAR,  -- goods | services | construction | other
    source_file        VARCHAR
);

CREATE TABLE IF NOT EXISTS core.grants (
    level              VARCHAR NOT NULL,
    source             VARCHAR NOT NULL,
    grant_id           VARCHAR,
    organization       VARCHAR,
    program            VARCHAR,
    program_from       VARCHAR,      -- 'description': the publisher left the program blank and its name was read there
    recipient          VARCHAR,
    recipient_name_kind VARCHAR,     -- as contracts.vendor_name_kind
    recipient_type     VARCHAR,
    recipient_city     VARCHAR,
    recipient_province VARCHAR,
    district           VARCHAR,  -- federal riding or city ward of the recipient
    description        VARCHAR,
    agreement_date     DATE,
    end_date           DATE,
    value              DECIMAL(18, 2),
    source_file        VARCHAR
);

-- Payments to a named payee without contract detail, e.g. Ontario Public
-- Accounts payments to vendors and transfer-payment recipients.
CREATE TABLE IF NOT EXISTS core.payments (
    level         VARCHAR NOT NULL,
    source        VARCHAR NOT NULL,
    fiscal_year   VARCHAR,
    period_start  DATE,
    period_end    DATE,
    organization  VARCHAR,
    program       VARCHAR,
    payee         VARCHAR,
    payee_name_kind VARCHAR,        -- as contracts.vendor_name_kind
    payment_type  VARCHAR,          -- vendor | transfer | other
    amount        DECIMAL(18, 2),
    source_file   VARCHAR
);

-- Staff of a government body in a year, in full-time equivalents: two people who each work half
-- the time are one. Not a count of people, and not money.
CREATE TABLE IF NOT EXISTS core.staffing (
    level         VARCHAR NOT NULL,
    source        VARCHAR NOT NULL,
    fiscal_year   VARCHAR,
    period_start  DATE NOT NULL,
    period_end    DATE NOT NULL,
    organization  VARCHAR,
    program       VARCHAR,
    measure       VARCHAR NOT NULL CHECK (measure IN ('actual', 'planned')),
    fte           DECIMAL(12, 2),
    source_file   VARCHAR
);

-- Public-sector salary disclosure (Ontario "Sunshine List").
CREATE TABLE IF NOT EXISTS core.public_salaries (
    level        VARCHAR NOT NULL,
    source       VARCHAR NOT NULL,
    year         INTEGER NOT NULL,
    sector       VARCHAR,
    employer     VARCHAR,
    last_name    VARCHAR,
    first_name   VARCHAR,
    job_title    VARCHAR,
    salary       DECIMAL(18, 2),
    benefits     DECIMAL(18, 2),
    source_file  VARCHAR
);

-- Expenses claimed by or for a named person: politicians, their offices,
-- ministers' staff and senior officials.
CREATE TABLE IF NOT EXISTS core.expenses (
    level         VARCHAR NOT NULL,
    source        VARCHAR NOT NULL,
    person_name   VARCHAR,
    role          VARCHAR,          -- mp | senator | mpp | minister | parliamentary_assistant | official | councillor | mayor | staff | other
    title         VARCHAR,          -- job title as published
    organization  VARCHAR,
    district      VARCHAR,          -- riding or ward
    party         VARCHAR,
    period_start  DATE,
    period_end    DATE,
    category      VARCHAR NOT NULL, -- travel | hospitality | office | staff_salaries | contracts | purchasing_card | other
    description   VARCHAR,
    amount        DECIMAL(18, 2),
    source_file   VARCHAR
);

CREATE TABLE IF NOT EXISTS core.bills (
    level            VARCHAR NOT NULL,
    source           VARCHAR NOT NULL,
    bill_id          VARCHAR NOT NULL,
    session          VARCHAR,
    number           VARCHAR,
    title            VARCHAR,
    bill_type        VARCHAR,
    sponsor          VARCHAR,
    status           VARCHAR,
    introduced_date  DATE,
    latest_date      DATE,
    source_file      VARCHAR
);

CREATE TABLE IF NOT EXISTS core.votes (
    level        VARCHAR NOT NULL,
    source       VARCHAR NOT NULL,
    vote_id      VARCHAR NOT NULL,  -- unique within level
    body         VARCHAR,           -- House of Commons, City Council, committee name
    session      VARCHAR,           -- parliament-session or council term
    vote_date    DATE,              -- as published, or else the first day of the meeting that voted
    vote_date_end DATE,             -- its last day, where only a meeting of several days is known
    likely_date  DATE,              -- first day of the meeting that probably voted: a guess, never used as the date
    likely_date_end DATE,
    date_found_by VARCHAR,          -- how a date the source leaves blank was found: meeting | next_council_meeting
    subject      VARCHAR,
    bill_number  VARCHAR,
    result       VARCHAR,
    yeas         INTEGER,
    nays         INTEGER,
    source_file  VARCHAR
);

CREATE TABLE IF NOT EXISTS core.vote_ballots (
    level        VARCHAR NOT NULL,
    source       VARCHAR NOT NULL,
    vote_id      VARCHAR NOT NULL,
    person_name  VARCHAR,
    party        VARCHAR,
    district     VARCHAR,
    ballot       VARCHAR CHECK (ballot IN ('yes', 'no', 'absent', 'paired', 'other')),
    source_file  VARCHAR
);

CREATE TABLE IF NOT EXISTS core.infrastructure_projects (
    level                   VARCHAR NOT NULL,
    source                  VARCHAR NOT NULL,
    project_id              VARCHAR,
    title                   VARCHAR,
    category                VARCHAR,
    program                 VARCHAR,
    organization            VARCHAR,  -- ministry or department giving the money
    recipient               VARCHAR,
    municipality            VARCHAR,
    province                VARCHAR,  -- two-letter code, for federal projects
    district                VARCHAR,  -- ward or riding, where published
    latitude                DOUBLE,
    longitude               DOUBLE,
    status                  VARCHAR,
    start_date              DATE,
    end_date                DATE,
    total_cost              DECIMAL(18, 2),
    government_contribution DECIMAL(18, 2),   -- this level's own share
    source_file             VARCHAR
);

-- What a language model read in published documents (package analysis/), kept apart from every
-- other table. Each record has a page and a quote that was found on that page, but the model can
-- still have misunderstood it: check the original. These amounts are never added to spending, or
-- to each other; "basis" is there so that no query can take them for another source.

-- One document that was read.
CREATE TABLE IF NOT EXISTS core.document_reads (
    level           VARCHAR NOT NULL,
    source          VARCHAR NOT NULL,
    document_id     VARCHAR NOT NULL,  -- joins the four tables below
    family          VARCHAR NOT NULL,  -- as in analysis/documents.yaml
    document_type   VARCHAR NOT NULL,
    publisher       VARCHAR,
    title           VARCHAR,
    published       VARCHAR,           -- YYYY-MM-DD, or only a year
    url             VARCHAR,
    pages           INTEGER,
    pages_not_read  INTEGER,           -- scans that could not be read
    pages_in_doubt  INTEGER,           -- scans on which two readings give different numbers, if read twice
    pages_repeated  INTEGER,           -- left out, as another file of the family has the same page
    audit_type      VARCHAR,           -- value_for_money | financial_statements | follow_up | ...
    period_audited  VARCHAR,           -- as written
    rating          VARCHAR,           -- the auditor's overall verdict, as worded, where it has one
    about           VARCHAR,           -- the bill or program a report costs, as written
    sign_convention VARCHAR,           -- how the document says its signs are to be read
    summary         VARCHAR,           -- written by the model, in plain language
    money_effect    VARCHAR,           -- for a bill: what it does to public money
    sections        INTEGER,
    records         INTEGER,
    rejected        INTEGER,           -- records left out because their quote did not hold
    amounts_printed INTEGER,           -- numbers in the text that look like money, each once a page
    amounts_missing INTEGER,           -- those of them that are in no record
    models          VARCHAR,
    prompt_version  VARCHAR,
    format          VARCHAR,           -- version of the output format, e.g. 'v1'
    read_at         TIMESTAMP,
    source_file     VARCHAR
);

-- One section of a document, in the model's words. A document without headings has one per
-- stretch of pages.
CREATE TABLE IF NOT EXISTS core.document_sections (
    level        VARCHAR NOT NULL,
    source       VARCHAR NOT NULL,
    document_id  VARCHAR NOT NULL,
    position     INTEGER NOT NULL,     -- order in the document
    heading      VARCHAR,              -- as in the document
    heading_from VARCHAR,              -- bookmarks | text; empty if it was not found in either
    first_page   INTEGER NOT NULL,     -- counted in the file
    last_page    INTEGER NOT NULL,
    summary      VARCHAR NOT NULL,
    model        VARCHAR,
    basis        VARCHAR NOT NULL CHECK (basis = 'model_read'),
    source_file  VARCHAR
);

-- An auditor's finding or recommendation, in the model's words with the document's quote.
CREATE TABLE IF NOT EXISTS core.document_findings (
    level          VARCHAR NOT NULL,
    source         VARCHAR NOT NULL,
    document_id    VARCHAR NOT NULL,
    organization   VARCHAR,
    program        VARCHAR,
    kind           VARCHAR,            -- finding | recommendation | follow_up
    number         VARCHAR,            -- printed with the recommendation, e.g. 1.33
    finding        VARCHAR NOT NULL,
    sector         VARCHAR,            -- one of core.sectors, chosen by the model
    seriousness       VARCHAR,         -- high | medium | low | not_stated, by the scale in the prompt
    seriousness_from  VARCHAR,         -- auditor_rating | stated_facts
    seriousness_basis VARCHAR,         -- the document's words that decide it
    answer         VARCHAR,            -- agreed | partly_agreed | disagreed
    response       VARCHAR,
    target_date    VARCHAR,            -- as written
    status         VARCHAR,            -- of an earlier recommendation: implemented | in_progress | ...
    status_from    VARCHAR,            -- auditor | management: who says so
    follows_up     VARCHAR,            -- the earlier report, as written
    amount         DECIMAL(18, 2),     -- in dollars; empty if the unit is not money or not stated
    amount_printed DOUBLE,
    unit           VARCHAR,            -- dollars | thousands | millions | billions | positions | count | percent
    amount_kind    VARCHAR,
    period         VARCHAR,            -- as written
    page           INTEGER NOT NULL,   -- counted in the file
    quote          VARCHAR NOT NULL,
    model          VARCHAR,
    in_doubt       BOOLEAN,            -- from a scan, and a second reading does not have the same number
    basis          VARCHAR NOT NULL CHECK (basis = 'model_read'),
    source_file    VARCHAR
);

-- One amount in a document, and what it measures.
CREATE TABLE IF NOT EXISTS core.document_figures (
    level          VARCHAR NOT NULL,
    source         VARCHAR NOT NULL,
    document_id    VARCHAR NOT NULL,
    organization   VARCHAR,
    program        VARCHAR,
    person         VARCHAR,            -- an elected member, for pay and expenses
    district       VARCHAR,
    section        VARCHAR,            -- of a bill
    label          VARCHAR NOT NULL,   -- the sentence or table row it is from, in a few words
    measure        VARCHAR,            -- which of its numbers this is, e.g. the column's heading
    kind           VARCHAR,            -- actual | planned | forecast | estimate | change | ...
    period         VARCHAR,            -- as written
    amount         DECIMAL(18, 2),     -- in dollars; empty if the unit is not money or not stated
    amount_printed DOUBLE,
    unit           VARCHAR,            -- dollars | thousands | millions | billions | positions | count | percent
    note           VARCHAR,            -- the reason a report gives for a variance
    category       VARCHAR,            -- spending | revenue | balance | debt | ...
    is_total       BOOLEAN,            -- a total of other rows, so not to be added to them
    reference      VARCHAR,            -- number of a project, contract, bill, vote or reserve
    direction      VARCHAR,            -- favourable | unfavourable, for a variance
    event          VARCHAR,            -- a trip or conference, for pay and expenses
    paid_by        VARCHAR,
    page           INTEGER NOT NULL,   -- counted in the file
    quote          VARCHAR NOT NULL,
    model          VARCHAR,
    in_doubt       BOOLEAN,            -- from a scan, and a second reading does not have the same number
    basis          VARCHAR NOT NULL CHECK (basis = 'model_read'),
    source_file    VARCHAR
);

-- Political contributions: private money given to parties, riding associations, candidates and
-- contestants. Never public spending. Each contribution is taken from one return only (see
-- ingest/donations.py). Donors' names and addresses are deliberately not here.
CREATE TABLE IF NOT EXISTS core.donations (
    level          VARCHAR NOT NULL,
    source         VARCHAR NOT NULL,
    recipient_type VARCHAR NOT NULL CHECK (recipient_type IN ('party', 'riding_association', 'candidate',
                       'nomination_contestant', 'leadership_contestant', 'third_party')),
    recipient      VARCHAR,
    party          VARCHAR,
    district       VARCHAR,          -- riding or ward
    office         VARCHAR,          -- what a municipal candidate ran for, as published
    event          VARCHAR,          -- election, contest or annual return, as published
    year           INTEGER,
    period_end     DATE,             -- end of the year, or election day
    -- small_total: one row for all contributions too small to be listed one by one
    -- candidate: the candidate or their spouse, where a file says so
    donor_class    VARCHAR NOT NULL CHECK (donor_class IN ('individual', 'small_total', 'business', 'union',
                       'other_organization', 'government', 'candidate', 'unknown')),
    donation_date  DATE,
    amount         DECIMAL(18, 2),   -- money and the value of goods and services
    returned       DECIMAL(18, 2),   -- the part of it given back, where a file says so
    return_status  VARCHAR NOT NULL CHECK (return_status IN ('reviewed', 'filed', 'interim')),
    -- true: the same money is in another row too, as when a party hands it on; leave it out of sums
    counted_elsewhere BOOLEAN NOT NULL,
    source_file    VARCHAR
);

-- Lobbying registers. A registration says whom someone means to lobby and about what; it is not a
-- record of a meeting, and has no dollar value. Lobbyists' names stay in schema raw.
CREATE TABLE IF NOT EXISTS core.lobbying_registrations (
    level           VARCHAR NOT NULL,
    source          VARCHAR NOT NULL,
    registration_id VARCHAR NOT NULL,
    client          VARCHAR,         -- on whose behalf: the client, or the organization itself
    -- what the register says the client is; NULL where it does not say. own_name: it holds the lobbyist's own name
    client_kind     VARCHAR CHECK (client_kind IN ('corporation', 'partnership', 'sole_proprietor', 'association', 'non_profit',
                        'own_name')),
    lobbyist_firm   VARCHAR,         -- consultant lobbyists only
    lobbyist_type   VARCHAR CHECK (lobbyist_type IN ('consultant', 'in_house_corporation', 'in_house_organization', 'voluntary')),
    status          VARCHAR CHECK (status IN ('active', 'inactive')),
    start_date      DATE,
    changed_date    DATE,
    end_date        DATE,
    goal            VARCHAR,         -- in the lobbyist's own words
    source_file     VARCHAR
);

CREATE TABLE IF NOT EXISTS core.lobbying_subjects (
    level           VARCHAR NOT NULL,
    source          VARCHAR NOT NULL,
    registration_id VARCHAR NOT NULL,
    subject         VARCHAR NOT NULL,
    source_file     VARCHAR
);

-- Whom a registration names as someone it means to lobby.
CREATE TABLE IF NOT EXISTS core.lobbying_targets (
    level           VARCHAR NOT NULL,
    source          VARCHAR NOT NULL,
    registration_id VARCHAR NOT NULL,
    -- institution: the federal registry does not say which kind each is
    target_type     VARCHAR NOT NULL CHECK (target_type IN ('minister_office', 'ministry', 'member', 'agency', 'institution')),
    target          VARCHAR NOT NULL,
    source_file     VARCHAR
);

-- Government money that a client says it got (federal: or expects), as the register asks. Its own words, without
-- amounts: only the federal registry asks for them (raw.federal_lobbying_funding).
CREATE TABLE IF NOT EXISTS core.lobbying_funding (
    level           VARCHAR NOT NULL,
    source          VARCHAR NOT NULL,
    registration_id VARCHAR NOT NULL,
    funder          VARCHAR NOT NULL CHECK (funder IN ('federal', 'ontario', 'toronto', 'other')),
    government      VARCHAR,         -- as published
    program         VARCHAR,
    source_file     VARCHAR
);

-- Contacts that took place: one office-holder on one day about one registration, or named in one federal
-- report. Ontario publishes none.
CREATE TABLE IF NOT EXISTS core.lobbying_communications (
    level            VARCHAR NOT NULL,
    source           VARCHAR NOT NULL,
    communication_id VARCHAR NOT NULL,
    registration_id  VARCHAR,
    client           VARCHAR,
    institution      VARCHAR,
    official_title   VARCHAR,        -- the public office-holder's title
    official_kind    VARCHAR CHECK (official_kind IN ('member', 'member_staff', 'employee', 'board_member', 'board_staff', 'adviser')),
    member_name      VARCHAR,        -- the elected member contacted, or whose staff was; nobody else is named
    method           VARCHAR,        -- as published, e.g. 'E-mail;Meeting'
    reports          INTEGER,        -- how many lobbyists reported it: the registrar counts each of them
    subject          VARCHAR,
    contact_date     DATE,           -- NULL for some of the first years
    source_file      VARCHAR
);

-- What office-holders declare to an ethics commissioner, and what the commissioner orders.
-- A declaration is what the rules ask for, not a sign of wrongdoing.
CREATE TABLE IF NOT EXISTS core.ethics_disclosures (
    level          VARCHAR NOT NULL,
    source         VARCHAR NOT NULL,
    declaration_id VARCHAR NOT NULL,
    person_name    VARCHAR,
    role           VARCHAR,          -- as published on the declaration
    kind           VARCHAR NOT NULL CHECK (kind IN ('gift', 'sponsored_travel', 'travel', 'recusal',
                       'agreed_measure', 'order', 'penalty', 'report', 'exemption')),
    rules          VARCHAR,          -- the Act (office-holders) or the Code (MPs)
    status         VARCHAR,          -- 'Superseded' or 'No Longer Applicable', where marked so
    counterpart    VARCHAR,          -- who gave the gift or paid for the trip
    description    VARCHAR,
    place          VARCHAR,
    value          DECIMAL(18, 2),   -- penalties only; gifts and trips are published without one
    forfeited      BOOLEAN,          -- gifts only
    start_date     DATE,
    end_date       DATE,
    disclosed_date DATE,
    source_file    VARCHAR
);

-- One capital project in a report's table of projects. Amounts in dollars.
CREATE TABLE IF NOT EXISTS core.document_projects (
    level          VARCHAR NOT NULL,
    source         VARCHAR NOT NULL,
    document_id    VARCHAR NOT NULL,
    organization   VARCHAR,
    program        VARCHAR,
    project        VARCHAR NOT NULL,
    reference      VARCHAR,            -- the project's number
    category       VARCHAR,            -- the group it is listed under
    is_total       BOOLEAN,
    period_end     VARCHAR,            -- YYYY-MM-DD: what "to date" means
    year_budget    DECIMAL(18, 2),
    year_spent     DECIMAL(18, 2),     -- to date
    year_projected DECIMAL(18, 2),     -- by year end
    total_budget   DECIMAL(18, 2),     -- for the whole life of the project
    total_spent    DECIMAL(18, 2),
    unit           VARCHAR,            -- as printed
    status         VARCHAR,
    delay_reason   VARCHAR,
    page           INTEGER NOT NULL,   -- counted in the file
    quote          VARCHAR NOT NULL,
    model          VARCHAR,
    in_doubt       BOOLEAN,
    basis          VARCHAR NOT NULL CHECK (basis = 'model_read'),
    source_file    VARCHAR
);

-- Lines of a financial statement or a published fiscal table that are not a department's spending:
-- a whole government's revenue, debt and interest, what tax breaks cost, the results of Crown
-- corporations, property tax, reserves, money written off. Never added to core.spending, which counts
-- part of the same money another way, and never added across sources, statements or governments.
CREATE TABLE IF NOT EXISTS core.finances (
    -- all: every government in Canada together, from Statistics Canada
    level         VARCHAR NOT NULL CHECK (level IN ('federal', 'ontario', 'toronto', 'all')),
    source        VARCHAR NOT NULL,
    fiscal_year   VARCHAR,          -- label as published
    period_start  DATE NOT NULL,
    period_end    DATE NOT NULL,    -- a balance is as of this day
    grain         VARCHAR NOT NULL CHECK (grain IN ('month', 'quarter', 'year')),
    organization  VARCHAR,          -- whose figure it is, if not the whole government's
    statement     VARCHAR NOT NULL, -- the table or schedule it is a line of
    item          VARCHAR NOT NULL,
    detail        VARCHAR,          -- a second heading, e.g. the class of property or the vote
    kind          VARCHAR NOT NULL CHECK (kind IN ('flow', 'balance')),
    measure       VARCHAR NOT NULL CHECK (measure IN ('actual', 'budget', 'planned', 'estimate')),
    -- true: worked out from other lines of the statement, or holding them; leave it out of sums
    is_total      BOOLEAN NOT NULL,
    amount        DECIMAL(18, 2),
    basis         VARCHAR NOT NULL, -- key of BASES in export/sources.py
    source_file   VARCHAR
);

-- Published counts that are not money: positions, people, cases.
CREATE TABLE IF NOT EXISTS core.counts (
    level         VARCHAR NOT NULL,
    source        VARCHAR NOT NULL,
    fiscal_year   VARCHAR,
    period_start  DATE NOT NULL,
    period_end    DATE NOT NULL,
    grain         VARCHAR NOT NULL CHECK (grain IN ('month', 'quarter', 'year')),
    organization  VARCHAR,
    item          VARCHAR NOT NULL,
    detail        VARCHAR,
    unit          VARCHAR NOT NULL,  -- positions | people | cases
    is_total      BOOLEAN NOT NULL,  -- true: holds other rows of the same source
    value         DOUBLE,
    source_file   VARCHAR
);

-- Who was at a meeting of an elected body, one row per member and session of the day.
CREATE TABLE IF NOT EXISTS core.attendance (
    level         VARCHAR NOT NULL,
    source        VARCHAR NOT NULL,
    term          VARCHAR,
    person_name   VARCHAR NOT NULL,
    body          VARCHAR NOT NULL,
    meeting       VARCHAR,
    session_date  DATE,
    session_type  VARCHAR,           -- Morning, Afternoon, Evening
    present       BOOLEAN,
    source_file   VARCHAR
);

-- Series that are not money: consumer price index and population (used to adjust figures), transit trips.
CREATE TABLE IF NOT EXISTS core.reference_series (
    series       VARCHAR NOT NULL,  -- cpi | population | transit_trips | an interest rate, in percent (bank_of_canada in sources.yaml)
    geography    VARCHAR NOT NULL,  -- Canada | Ontario | Toronto, or a transit agency
    period_date  DATE NOT NULL,
    value        DOUBLE,
    source       VARCHAR NOT NULL,
    source_file  VARCHAR
);

-- Hand-maintained: which sector an organization/program belongs to.
CREATE TABLE IF NOT EXISTS core.sector_map (
    level                VARCHAR NOT NULL,
    organization_pattern VARCHAR NOT NULL,  -- SQL ILIKE pattern
    program_pattern      VARCHAR,           -- optional SQL ILIKE pattern
    sector               VARCHAR NOT NULL
);

-- One row per loader run, for the "data as of" notes on the dashboard.
CREATE TABLE IF NOT EXISTS core.load_log (
    source     VARCHAR NOT NULL,
    core_table VARCHAR NOT NULL,
    row_count  BIGINT,
    loaded_at  TIMESTAMP DEFAULT current_timestamp
);

-- The same for schema held, apart so that what is published never mentions it.
CREATE TABLE IF NOT EXISTS held.load_log (
    source     VARCHAR NOT NULL,
    core_table VARCHAR NOT NULL,
    row_count  BIGINT,
    loaded_at  TIMESTAMP DEFAULT current_timestamp
);

-- What each loader read last time it ran, so an unchanged loader is skipped.
CREATE TABLE IF NOT EXISTS core.load_state (
    loader      VARCHAR PRIMARY KEY,   -- e.g. federal.contracts
    fingerprint VARCHAR NOT NULL,      -- hash of the loader's code and input files
    inputs      VARCHAR NOT NULL,      -- JSON list of [spider, name] folders it read
    loaded_at   TIMESTAMP DEFAULT current_timestamp
);
