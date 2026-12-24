# TODO

What is left, as checked against the files, the database and the publishers' sites on 2026-12-24. Sources, reasons and commands are in [`ACCESS_LOG.md`](ACCESS_LOG.md); the design is in [`DESIGN.md`](DESIGN.md).

Done and removed from this list: project setup, all spiders, all loaders for structured data, sector mapping, inflation and population adjustment, signals, the site, the drill-down, money votes and grants by riding. The manual checks of ola.org's data page (it offers MPP contact details and links to expenses only), the MP pay table, the CIHI link, the Fiscal Monitor page and the Senate (no CSV export) are also settled.

## Decided by the owner

- 2026-12-24: **Personnel spending per full-time equivalent** shows every year, however extreme, with a note that names and explains the extreme ones.
- 2026-12-24: **Who was paid** keeps every file, every year from 2002-03 and ten payees per program and year. The size of `web/static/data/explore/federal/payees/` (120 files, 9 MB) is accepted.
- 2026-12-24: **CanadaBuys** is kept. Its tables stay in raw, and the central buying department's contracts have a section of their own on the Contracts page, never added to the disclosed contracts.
- 2026-12-24: the site's name is **Canada Public Money Tracker**. The flags of Canada and Ontario identify their governments, and every page shares one preview image.

## Needs the owner

- [ ] **PDF analysis: confirm and start.** The step is built, and nothing has been sent yet. In order: answer the format questions in `DESIGN.md` ("PDF analysis"); put `OPENROUTER_API_KEY` in `.env`; run `uv run python -m analysis eval --budget 1` and choose the models; set the budget in `analysis/config.yaml`; say which families go first.
- [ ] **Toronto meeting system**: ask the City Clerk for agenda attachments, to complete the variance and remuneration reports.
- [ ] **Toronto councillor expenses after March 2016**: open the routine disclosure page in a browser, or ask clksupp@toronto.ca for the data.
- [ ] **Public Accounts volumes before 2023**: read and accept the archive's terms, or rely on the open data tables, which are loaded from 2002-03.
- [ ] **Highland Creek award** ($605,322,700, October 2026): keep or exclude until confirmed? And ask supplychain@toronto.ca about the three amounts that look like missing decimal points.
- [ ] **Flag of Toronto**: the City's terms conflict (`web/src/lib/assets/flags/README.md`). Ask protocol@toronto.ca, or decide to show it under the City's public page, which asks for permission only for commercial uses.
- [ ] **Terms of use**: ten sources limit reuse, ask for permission or state no terms (table at the end of `ACCESS_LOG.md`). Owner decided on 2026-12-24 to keep showing them as they are and that the site is and stays non-commercial (no ads, no paid use), which several of those terms require. Still open: whether to write to the Canadian Institute for Health Information (copyright@cihi.ca) and the Library of Parliament for permission.
- [ ] **Which new sources to add** (see the last section).

## Blocked at source

Nothing to build until the publisher changes something or answers a request. Contacts and addresses are in `ACCESS_LOG.md`.

- [ ] 62 older Parliamentary Budget Officer publications (HTTP 403).
- [ ] Two Ontario 2016-17 Estimates pages (HTTP 403).
- [ ] Ontario ministry revenue for 2014-15 and 2015-16 (not published as data).
- [ ] Auditor General of Canada reports before 2022 (old site gone).
- [ ] Bill sponsors (blank in LEGISinfo's list).

## Not yet built

### Keep the data current

- [ ] **One list in `sources.yaml` still needs a new line** when a report comes out: Toronto's variance reports, because the meeting system that lists them refuses scripts. Sessions, Public Accounts, Ontario budgets and ola.org pages are now found from the publishers' own lists.
- [ ] Monthly run with Windows Task Scheduler (none is set up).

### Pull and load

- [ ] Ontario Supplementary Estimates (asked for during a year), and the standard accounts inside the Estimates pages: saved, not read. The revenue tables of the quarterly finances are not read either.
- [ ] Ontario municipal returns: only Toronto's rows are loaded from the yearly files, which hold every municipality. The provincial summaries (276 files) and Toronto workbooks (17) are not read.

### Loaded but not on the site

- [ ] Public Accounts of Canada: spending by type from 2002-03 to 2010-11 (`core.spending`, source `public_accounts.standard_objects`) and transfers by province (`raw.federal_transfers_by_province`).
- [ ] Ontario bills and votes from 1995 to June 2022.
- [ ] Toronto capital project pipeline, open solicitations and police spending by division (`raw.toronto_capital_pipeline`, `raw.toronto_open_solicitations`, `raw.toronto_police_divisions`).
- [ ] Senate line items and contracts (April 2019 on); House of Commons line items (July 2020 on, first full pull running on 2026-12-24).
- [ ] GC InfoBase: staff by program (`core.staffing`; the explorer shows organizations), and departments' own explanations for being over or under plan (`raw.infobase_plan_explanations`, useful beside the "over plan" signal).
- [ ] Ontario Estimates for 2026-27 by ministry and program (`core.spending`, source `ontario.estimates`): the explorer has no year for them until the accounts come out.
- [ ] Toronto incentive recipients (82 rows) and municipal finance (10-10-0020).
- [ ] Police budgets for 2024 to 2026 exist, but actual spending stops at 2023.

### PDF analysis (built; waits for the format decision and a key)

- [ ] Describe `analysis.documents`, `analysis.findings` and `analysis.figures` in `export/sources.py`, with a basis of their own, before the first results are exported: the About page lists every loaded source.
- [ ] Show the results on the site: audit findings by organization, and a link from a program to what the auditor said of it.
- [ ] Toronto variance reports (53) and council remuneration reports (30 PDFs, 8 web pages).
- [ ] Auditor general findings: Ontario (1,288 files), Toronto (715), Canada (149). Needed for the "auditor findings" signal, which the site says it does not cover.
- [ ] MPP annual expense reports, 2015-16 to 2025-26 (11 PDFs).
- [ ] Parliamentary Budget Officer (826), Fiscal Monitor (320), Public Accounts of Canada (12), Ontario budgets (21): saved, no use decided.

## New sources to consider

Never in the design. None is pulled. In order of value to the project's goals:

1. Political donations: Elections Canada (https://www.elections.ca/content.aspx?section=fin&dir=oda&document=index&lang=e), Elections Ontario (https://finances.elections.on.ca/en/finances-overview), Toronto (`elections-campaign-contributions`).
2. Lobbying: federal (https://lobbycanada.gc.ca/en/open-data/ refuses our bot, HTTP 403), Toronto (`lobbyist-registry`), Ontario (https://lobbyist.oico.on.ca/).
3. Conflict of interest registry for federal office-holders and MPs (https://www.ethicscanada.ca/en/public-registry).
4. Expenses of Ontario ministers and agency executives (https://www.ontario.ca/page/travel-meal-and-hospitality-expenses).
5. Main and Supplementary Estimates by purpose, and departmental results reports (canada.ca, Treasury Board Secretariat).
6. TTC, Toronto Police Services Board (https://tpsb.ca/), school board and hospital financial reports; federal position reclassifications (open.canada.ca).
