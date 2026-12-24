# TODO

What is left, as checked against the files, the database and the publishers' sites on 2026-12-24. Sources, reasons and commands are in [`ACCESS_LOG.md`](ACCESS_LOG.md); the design is in [`DESIGN.md`](DESIGN.md).

Done and removed from this list: project setup, all spiders, all loaders for structured data, sector mapping, inflation and population adjustment, signals, the site, the drill-down, money votes and grants by riding. The manual checks of ola.org's data page (it offers MPP contact details and links to expenses only), the MP pay table, the CIHI link, the Fiscal Monitor page and the Senate (no CSV export) are also settled.

## Needs the owner

- [ ] **Confirm the PDF extraction formats** in `DESIGN.md` ("PDF analysis"): the two record shapes, dollars or millions, and which model. Then put `OPENROUTER_API_KEY` in `.env`. This blocks every PDF item under "Not yet built". No `prompts/`, `data/extracted/` or `.env` exists yet.
- [ ] **CanadaBuys** (28 files): fetch with a browser, or leave out? Low priority; it overlaps the contracts already loaded.
- [ ] **Toronto meeting system**: ask the City Clerk for agenda attachments, to complete the variance and remuneration reports.
- [ ] **Toronto councillor expenses after March 2016**: open the routine disclosure page in a browser, or ask clksupp@toronto.ca for the data.
- [ ] **Public Accounts volumes before 2023**: read and accept the archive's terms, or rely on the open data tables below.
- [ ] **How much history to pull**: House of Commons line items for the other 24 quarters (about 25,000 requests), Senate line items for 2019 to 2023 (about 3,000), Ontario bills and votes before August 2022.
- [ ] **Highland Creek award** ($605,322,700, October 2026): keep or exclude until confirmed? And ask supplychain@toronto.ca about the three amounts that look like missing decimal points.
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

- [ ] **Make the normal pull fetch what it now leaves out.** `pipeline.py pull` runs every spider without options, so new House of Commons member votes (`parliament -a ballots=1`), Senate line items (`senate_expenses -a details=1`), Commons line items (`commons_expenses -a details=1`) and Fiscal Monitor issues (`reports -a only=fiscal_monitor`) stop at today's copies. Member votes matter most: new votes will load without them.
- [ ] **Lists in `sources.yaml` that need a new line** each year or session: parliamentary sessions, Public Accounts volumes, Ontario budgets, ola.org vote sessions, Toronto variance reports.
- [ ] Monthly run with Windows Task Scheduler (none is set up).

### Fix

- [ ] The `reports` spider reads only links inside a page's `<main>`, which loses the 2018 and 2019 Ontario Budget PDFs. The 2016 fall statement has no start page. Check other sites for the same loss.
- [ ] The Ontario page says revenue is missing for 2020-21. It is loaded now: correct the sentence in `export/pages/levels.py` (line 449).
- [ ] Say which total each figure uses. The site shows federal spending for 2025-26 as $555B, $537B, $478B and $475B, and Toronto's social services share for 2025 as both 31% and 26%. Suggested fix: one short "counted as" label per source in `export/sources.py`, printed next to every total and share.

### Pull and load

- [ ] House of Commons member votes for sessions 42-1, 43-1 and 43-2 (1,590 votes; about 1,600 requests). Votes on public money in those years have no member detail until then.
- [ ] Fiscal Monitor: the 135 missing issues now load again.
- [ ] Public Accounts of Canada data tables (transfer payments by recipient, professional services by supplier; 2003 to 2026).
- [ ] Ontario Estimates (534 pages) and quarterly finances (20 pages): saved, not loaded.
- [ ] Ontario municipal returns: only Toronto's rows are loaded from the yearly files, which hold every municipality. The provincial summaries (276 files) and Toronto workbooks (17) are not read.

### Loaded but not on the site

- [ ] CIHI health spending for Ontario (`raw.cihi_ontario_health_spending`, 1975 to 2026).
- [ ] Senate line items and contracts; House of Commons line items (one quarter).
- [ ] Federal contracts of $10,000 and under (`raw.federal_small_contracts`).
- [ ] GC InfoBase: staffing, transfer payments, and departments' own explanations for being over or under plan (`raw.infobase_plan_explanations`, useful beside the "over plan" signal).
- [ ] Toronto incentive recipients (82 rows), consolidated spending by function (table 10-10-0005) and municipal finance (10-10-0020).
- [ ] Police budgets for 2024 to 2026 exist, but actual spending stops at 2023.

### PDF analysis (waits for the format decision)

- [ ] Prompts, extraction script, schema validation, review folder.
- [ ] Toronto variance reports (53) and council remuneration reports (30).
- [ ] Auditor general findings: Ontario (1,288 files), Toronto (715), Canada (149). Needed for the "auditor findings" signal, which the site says it does not cover.
- [ ] MPP annual expense reports, 2015-16 to 2025-26 (11 PDFs).
- [ ] Parliamentary Budget Officer (826), Fiscal Monitor (186), Public Accounts of Canada (12), Ontario budgets (18): saved, no use decided.

## New sources to consider

Never in the design. None is pulled. In order of value to the project's goals:

1. Public Accounts of Canada data tables (open.canada.ca), as above: what was actually paid, by recipient and supplier.
2. Toronto capital projects pipeline and procurement pipeline (open.toronto.ca: `capital-project-pipeline`, `procurement-pipeline`).
3. Political donations: Elections Canada (https://www.elections.ca/content.aspx?section=fin&dir=oda&document=index&lang=e), Elections Ontario (https://finances.elections.on.ca/en/finances-overview), Toronto (`elections-campaign-contributions`).
4. Lobbying: federal (https://lobbycanada.gc.ca/en/open-data/ refuses our bot, HTTP 403), Toronto (`lobbyist-registry`), Ontario (https://lobbyist.oico.on.ca/).
5. Conflict of interest registry for federal office-holders and MPs (https://www.ethicscanada.ca/en/public-registry).
6. Expenses of Ontario ministers and agency executives (https://www.ontario.ca/page/travel-meal-and-hospitality-expenses).
7. Main and Supplementary Estimates by purpose, and departmental results reports (canada.ca, Treasury Board Secretariat).
8. TTC, Toronto Police Services Board (https://tpsb.ca/), school board and hospital financial reports; federal position reclassifications (open.canada.ca).
