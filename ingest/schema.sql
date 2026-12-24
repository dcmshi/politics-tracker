-- Standard tables every source is loaded into. Amounts are Canadian dollars
-- (not thousands or millions), stored as exact cents so that a sum does not
-- depend on the order of the rows. "level" is federal | ontario | toronto.
-- There are no primary keys: one on contracts made a reload 40 times slower.
-- Every row keeps "source" (which loader wrote it) and "source_file".

CREATE SCHEMA IF NOT EXISTS raw;   -- source files as published, one table each
CREATE SCHEMA IF NOT EXISTS core;  -- standard tables below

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
    recipient          VARCHAR,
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
    role          VARCHAR,          -- mp | senator | mpp | minister | official | councillor | mayor | staff | other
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
    vote_date    DATE,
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

-- Series used to adjust figures: consumer price index, population.
CREATE TABLE IF NOT EXISTS core.reference_series (
    series       VARCHAR NOT NULL,  -- cpi | population
    geography    VARCHAR NOT NULL,  -- Canada | Ontario | Toronto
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

-- What each loader read last time it ran, so an unchanged loader is skipped.
CREATE TABLE IF NOT EXISTS core.load_state (
    loader      VARCHAR PRIMARY KEY,   -- e.g. federal.contracts
    fingerprint VARCHAR NOT NULL,      -- hash of the loader's code and input files
    inputs      VARCHAR NOT NULL,      -- JSON list of [spider, name] folders it read
    loaded_at   TIMESTAMP DEFAULT current_timestamp
);
