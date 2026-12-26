# TODO

What is left, as checked against the files, the database and the publishers' sites on 2026-12-24. Sources, reasons and commands are in [`ACCESS_LOG.md`](ACCESS_LOG.md); the design is in [`DESIGN.md`](DESIGN.md).

Done and removed from this list: project setup, all spiders, all loaders for structured data, sector mapping, inflation and population adjustment, signals, the site, the drill-down, money votes and grants by riding. The manual checks of ola.org's data page (it offers MPP contact details and links to expenses only), the MP pay table, the CIHI link, the Fiscal Monitor page and the Senate (no CSV export) are also settled.

## Decided by the owner

All on 2026-12-24 unless a date is given. The reasons and the full record are in `DESIGN.md`, section 8.

**Figures and what they count**
- **Personnel spending per full-time equivalent** shows every year, however extreme, with a note that names and explains the extreme ones.
- **Who was paid** keeps every file, every year from 2002-03 and ten payees per program and year. The size of `web/static/data/explore/federal/payees/` (120 files, 9 MB) is accepted.
- **CanadaBuys** is kept. Its tables stay in raw, and the central buying department's contracts have a section of their own on the Contracts page, never added to the disclosed contracts. Standing offers that carry a value stay in its figures. Its overlap with the disclosed contracts is printed as a range, strict to loose matching (44% to 57% in December 2026), worked out at each export.
- **Possible duplicates** (2026-12-25): grants and contracts of $1 million or more that match another are marked and listed, and stay in every total.
- **Canadian Grain Commission** (2026-12-25) stays in the "approved money not spent" signal, with the ordinary explanation: the money is in its revolving fund.
- **Names withheld or left out** (2026-12-25), such as a vendor called "REDACTED": in the totals, in no ranking or share, and labelled by the reason (withheld by the publisher, not filled in, only a kind of supplier or recipient, or many recipients in one entry). **Batch reports** of federal grants have a chart of their own beside the ranking of recipients.
- **Federal grants by program** (2026-12-25): where a department leaves the program blank, it is read from the description. Only a text that names a program counts; the rest stays "not filled in", and the page says how much was read this way.
- **Federal headline total** (2026-12-25) stays the monthly one. The monthly and the audited totals measure the same thing; the audited one is higher in every year checked, because costs are added when the year is closed. For closed years the audited spending total is shown beside it, with the steps between them.
- **Transit "below its own past"** (2026-12-25): the margin and the flag stay as built, although most services raise it (17 of 22).
- **School boards over plan** (2026-12-25): the rule stays as built (17 boards). What was spent beyond extra revenue is shown as a second reading.
- **Lobbying of Toronto's council** (2026-12-25): members are named with the number of contacts lobbyists reported with them and their staff.
- **Finance signals** (2026-12-25), with the lines as proposed: school boards 5% or more above plan in 3 of 6 years; Crown corporations with a net loss above $10 million in 3 of 5; debts given up at twice an organization's usual year and $50 million or more; interest taking a larger share of revenue 3 years in a row.
- **Penalties under a sitting member's name** (2026-12-25) stay, each with the words that it is for a report or declaration not made in time.
- **Well-known companies** (2026-12-25), such as Amazon and Rogers, are not hidden as suppliers. Private people still are.
- **Sources with restrictive or unclear terms** (table at the end of `ACCESS_LOG.md`) keep being shown as they are, the Canadian Institute for Health Information and the Library of Parliament included.

**Sources and fetching**
- **Browser fetching is approved** for Toronto's development charge revenues and the City's provincial return, and for CanadaBuys (`browser: true` in `sources.yaml`), besides the Toronto files and the federal infrastructure list approved earlier. Approved on 2026-12-25 and fetched: Toronto's lobbyist registry, its 2018 campaign contributions, its paramedic files, the TTC's ridership since 1985, and the federal Community-Building and Public Transit Funds. Any other dataset still needs the owner's word.
- **Canada Post stays in federal transport money** (2026-12-25): the sector map puts it there, it is in the federal total on the Transportation page, and the page says so.
- **Held data** (2026-12-25): Elections Ontario, Metrolinx, the TTC and Ontario Health ask for written consent in their terms. Their data is fetched for local analysis, and nothing of it is published until the consent is recorded in `consents.yaml`. Requests are drafted later.
- **Federal lobbying files** (2026-12-25): the owner saves the four files by hand, because the site stops the spiders and the browser step. Saved and loaded the same day.
- **In scope**: political donations, lobbying registries, the federal ethics registry, and Ontario travel and hospitality expenses, for all three governments where they exist.

**The site**
- The name is **Canada Public Money Tracker**. It is an **independent, non-commercial** project (no ads, no paid use), and says so on every page.
- **Each government has two pages** (2026-12-25): what it spends, and its finances. The federal page had grown too long.
- A maple leaf marks the site; the flags of Canada and Ontario identify their governments; every page shares one preview image.
- The site is **deployed on Render** as a static site (https://public-money-tracker.onrender.com) and redeploys on every push to `main` that changes `web/`. Since 2026-12-26 the service is linked to `render.yaml` as a Blueprint: a change to that file on `main` changes the live service. It applied the headers that let pages on other sites read the data files.
- **Working notes stay local** (2026-12-26): the sessions' folder of findings, one-off scripts and logs is at `scratch/`, git-ignored. `scratch/README.md` lists what is worth using again. It holds held data, so none of it is ever committed.
- Every page links to the public repository and **welcomes contributions** (`CONTRIBUTING.md`, `AGENTS.md`).
- The site is **easy for programs to read**: `llms.txt`, a data catalogue, published schemas and a Markdown summary per page, split by section where it is long. `llms-full.txt` is a short overview (2026-12-25), and `docs/data-access.md` explains the files. The "worth a closer look" summary **names the top items** of each signal, each under its rule and its ordinary reason.

**PDF analysis (OpenRouter)**
- **Every important figure** is extracted from every document type, budgets included, so that numbers can be recovered later without paying to read a document again.
- **Summaries**: one for the document and one for each of its sections.
- **Council pay reports are read**: they name elected members, who hold public office.
- **Budget**: all runs together are capped at US$25.
- **Audit findings** carry a seriousness, resting on the document's own words, and one of the project's sectors.
- **Order**: the models are compared, and the scanned pages read by two models, before the full run.
- **Providers that keep prompts or train on them are allowed**, for the lower price: the documents are public.

## Needs the owner

- [ ] **PDF analysis: start.** Nothing has been sent yet. In order:
  1. put `OPENROUTER_API_KEY` in `.env`, and set a spending limit on the key at OpenRouter;
  2. spot-check a few rows of `analysis/scans.yaml` against the scanned pages;
  3. `uv run python -m analysis eval --budget 5` (expected to cost $3.70), and choose the models in `analysis/config.yaml`;
  4. `uv run python -m analysis ocr --budget 2`, which reads the scanned pages with two models (expected $1.12);
  5. the small families first: `--only toronto_variance_reports,toronto_council_remuneration,toronto_council_remuneration_web,ontario_member_expenses --budget 10` (expected $7 to $9).
- [ ] **PDF analysis: the cap.** The default set is expected to cost $58 ($44 at the prices in force until 2026-12-31), above the $25 cap. Decide what to leave out, use a cheaper stronger model, or raise the cap.
- [ ] **PDF analysis: the fields listed as waiting** in `DESIGN.md` ("What the documents contain"). Adding one later means paying to read those documents again.
- [ ] **Toronto meeting system**: ask the City Clerk for agenda attachments, to complete the variance and remuneration reports.
- [ ] **Toronto councillor expenses after March 2016**: open the routine disclosure page in a browser, or ask clksupp@toronto.ca for the data.
- [ ] **Public Accounts volumes before 2023**: read and accept the archive's terms, or rely on the open data tables, which are loaded from 2002-03.
- [ ] **Highland Creek award** ($605,322,700, October 2026): keep or exclude until confirmed? And ask supplychain@toronto.ca about the three amounts that look like missing decimal points.
- [ ] **Flag of Toronto**: the City's terms conflict (`web/src/lib/assets/flags/README.md`). Ask protocol@toronto.ca, or decide to show it under the City's public page, which asks for permission only for commercial uses.
- [ ] **Flag beside the federal page heading**: keep it, or limit flags to the navigation and cards? On phones it sits close to the words "Government of Canada".
- [ ] **Still undecided from earlier**: thresholds of the signals (25% and $50 million; single bid 50%); the default order of "Over plan"; Ontario's headline total (audited accounts or the Financial Accountability Office); whether to make the CI jobs required checks.
- [ ] **Terms of use**: ten sources limit reuse, ask for permission or state no terms (table at the end of `ACCESS_LOG.md`). Owner decided on 2026-12-24 to keep showing them as they are and that the site is and stays non-commercial (no ads, no paid use), which several of those terms require. Still open: whether to write to the Canadian Institute for Health Information (copyright@cihi.ca) and the Library of Parliament for permission.
- [ ] **Which new sources to add** (see the last section).
- [ ] **Licence of the federal lobbying registry**: it is not in the saved files, and the site refuses our requests. Open https://lobbycanada.gc.ca/en/open-data/open-data-licence-agreement/ in a browser and put what it asks in `LICENCES` in `export/sources.py`, before a page shows the data.
- [ ] **Requests for consent** to Elections Ontario, Metrolinx, the TTC and Ontario Health: draft and send them. What each has to cover is in `CONSENT_NEEDED` in `export/sources.py`, and whom to write to in `ACCESS_LOG.md`. For each that agrees: a record in `consents.yaml`, then `held: false` in `sources.yaml`.
- [ ] **Held TTC files still missing**: 54 board papers of 2015 to 2017 and 78 chief executive's reports. `uv run scrapy crawl reports -a only=ttc_board,ttc_ceo_reports` goes on where it stopped (about half an hour).
- [ ] **Metrolinx's cost table per project** (every quarter since 2018) and the TTC's table of large projects are in PDFs, some as pictures. Write a loader into schema `held` once Metrolinx or the TTC is likely to agree.
- [ ] **Held documents and the PDF analysis**: no model reads them. Decide only once a publisher has agreed: reading them sends them to OpenRouter.
- [ ] **Named donors**: names of private donors are in schema raw only, never in core or on the site. Should any ever be shown, for example businesses and unions before 2007?
- [ ] **Ontario's data catalogue API**: robots.txt forbids it to scripts. Ask the Ontario Data Catalogue whether this project may use `/api/3/action/package_show`: one request a dataset instead of up to two a file, with exact dates.

## Blocked at source

Nothing to build until the publisher changes something or answers a request. Contacts and addresses are in `ACCESS_LOG.md`.

- [ ] 62 older Parliamentary Budget Officer publications (HTTP 403).
- [ ] Two Ontario 2016-17 Estimates pages (HTTP 403).
- [ ] Ontario ministry revenue for 2014-15 and 2015-16 (not published as data).
- [ ] Auditor General of Canada reports before 2022 (old site gone).
- [ ] **Upgrade Pillow** when a fixed version is published (Dependabot alert 1, medium: a whole-number division that overflows in its `ImageMath` module can crash the program). Every version up to the one in `uv.lock` is affected and no fix is out, so Dependabot opened no pull request. This project never uses `ImageMath`: Pillow only turns pages of scanned PDFs into JPEGs (`page_image` in `analysis/text.py`). Then: `uv lock --upgrade-package pillow`.

## Not yet built

### Keep the data current

- [ ] **One list in `sources.yaml` still needs a new line** when a report comes out: Toronto's variance reports, because the meeting system that lists them refuses scripts. Sessions, Public Accounts, Ontario budgets and ola.org pages are now found from the publishers' own lists. So do Finance Canada's Fiscal Reference Tables each November (`fiscal_reference_tables`) and the federal Main Estimates each spring (`main_estimates_...`).
- [ ] Monthly run with Windows Task Scheduler (none is set up).
- [ ] The federal lobbying files are renewed weekly, and only by hand here: save them again (`uv run python pipeline.py by_hand`) before each refresh that should have them.

### Pull and load

- [ ] **A loader for the March issues of the Fiscal Monitor** (PDFs, saved by `reports`): the federal accounts line by line before the year is closed, so that the federal pages can show which lines of spending and revenue make up the difference to the audited accounts. Today that is worked out for the totals only.
- [ ] Files of the federal lobbying registry that are not loaded, in order of worth. Their columns are known now:
  1. `Registration_BeneficiariesExport`: the parent company, subsidiaries and coalition members of a client, which would put one group's registrations together. Leave out the addresses, and the persons with a direct interest.
  2. The descriptions in `Registration_SubjectMatterDetailsExport` and `Communication_SubjectMatterDetailsExport`: what the lobbying is about, in the lobbyist's words. The first would fill `goal` in `core.lobbying_registrations`. Free text can name people.
  3. `Registration_PublicOfficeExport`, with the two lists of lobbyists: public offices they held before. Personal, so only ever counted, by institution.
  4. `Registration_CommunicationTechniquesExport`: how a lobbyist means to make contact. Of little use.
- [ ] Ontario municipal returns: the provincial summaries (276 files) and Toronto workbooks (17) are saved, not read. They repeat the yearly files, which are loaded for every municipality from 2009 (`raw.fir_municipalities`, 11 schedules).

### Loaded but not on the site

- [ ] **Lobbying of the federal government**: loaded and checked on 2026-12-26 (registrations, institutions, subjects, contacts and whose money clients say they get), and on no page yet. The queries `export/queries/lobbying_*.sql` take the level. Before a page shows it: the licence (above); members named only if they are in the list of members, as names are typed by hand; clients through `export/private.py`, as some are people; institutions from the registry's own list, as those typed by hand can hold a name. The rules are in `DESIGN.md`, section 3.5, and the limits in `ACCESS_LOG.md`.
- [ ] From the official APIs (`ingest/apis.py`): declared conflicts of interest (never the reasons given).
- [ ] Toronto's section 37 contributions: 1,435 of them with ward, date and value, $1.6 billion since 1984 (`raw.toronto_section_37`).
- [ ] Finances beyond spending (`core.finances`, `core.counts`, `core.attendance`; described in `export/sources.py`, queries `export/queries/finances_*.sql`), in order of value: federal debt and interest since 1966-67 and Ontario's since 1990-91; what tax breaks cost; taxes owed, written off and lost; all governments together (revenue, cost, debt); Toronto's property tax by class, debt and reserves; school boards' budgets against spending; Crown corporations; Ontario's revenue by source; council attendance; the plan by type of spending beside what was spent.
- [ ] Other municipalities (`raw.fir_municipalities`): comparing Toronto with them needs a year nearly all have filed (2022 is the last with all 444), figures per household or person, and regions added to the towns inside them.
- [x] Federal contributions and public support for parties ("Money in politics"); declarations in the ethics registry, Ontario ministries' travel claims, and the expense lines of MPs and senators ("Politicians").
- [ ] Toronto ambulance incidents by kind and priority since 2017 (`raw.toronto_ambulance_incidents`), once it is known why priorities changed in 2025; TTC trips by fare, vehicle and kind of day to 2019 (`raw.ttc_ridership`).
- [ ] Lobbying in Ontario: whom each registration names and what it is about, once most registrations have been read (`export/queries/lobbying_*.sql` are ready). Only counts are shown. The rules are in `DESIGN.md`, section 3.5.
- [ ] Public Accounts of Canada: spending by type from 2002-03 to 2010-11 (`core.spending`, source `public_accounts.standard_objects`) and transfers by province (`raw.federal_transfers_by_province`).
- [ ] Ontario bills and votes from 1995 to June 2022.
- [ ] Toronto capital project pipeline, open solicitations and police spending by division (`raw.toronto_capital_pipeline`, `raw.toronto_open_solicitations`, `raw.toronto_police_divisions`).
- [ ] GC InfoBase: staff by program (`core.staffing`; the explorer shows organizations), and departments' own explanations for being over or under plan (`raw.infobase_plan_explanations`, useful beside the "over plan" signal).
- [ ] Ontario Estimates for 2026-27 by ministry and program (`core.spending`, source `ontario.estimates`): the explorer has no year for them until the accounts come out.
- [ ] Toronto incentive recipients (82 rows) and municipal finance (10-10-0020).
- [ ] Police budgets for 2024 to 2026 exist, but actual spending stops at 2023.

### PDF analysis (built; waits for a key and the choice of models)

- [ ] Describe `analysis.documents`, `analysis.sections`, `analysis.findings`, `analysis.figures` and `analysis.projects` in `export/sources.py`, with a basis of their own, before the first results are exported: the About page lists every loaded source.
- [ ] Show the results on the site: audit findings by organization, and a link from a program to what the auditor said of it.
- [ ] The TTC first: 6 budget notes and statements (`toronto_transit_reports`), 29 reports of the auditor general and the variance reports hold what no data file does (budget against spending, the repair backlog, audit findings). The Transportation page lists the audit reports as not read yet.
- [ ] Toronto variance reports (53) and council remuneration reports (30 PDFs, 8 web pages): ready to be read.
- [ ] Auditor general findings: Ontario (1,288 files), Toronto (715), Canada (149). Needed for the "auditor findings" signal, which the site says it does not cover.
- [ ] MPP annual expense reports, 2015-16 to 2025-26 (11 PDFs).
- [ ] Parliamentary Budget Officer (826) and Ontario budgets (21): in the default set. Fiscal Monitor (320) and Public Accounts of Canada (12): read only when named, as most of their figures are already loaded from data files.

## New sources to consider

Checked on 2026-12-25; what is worth adding from here on:

1. Toronto Police Services Board (https://tpsb.ca/, robots.txt allows us) and Toronto Community Housing: budgets and financial statements in PDFs, for the PDF reading step.
2. Departmental Plans and Results Reports: the figures are in GC InfoBase, which is loaded; the text is one web page per department and year.
3. Colleges and universities one by one: Statistics Canada has Ontario totals only.
4. Federal Supplementary Estimates by type of spending (a dataset for each, open.canada.ca): by vote they are loaded from 2000-01.
