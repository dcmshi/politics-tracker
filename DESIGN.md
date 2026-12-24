# Politics Tracker — Design Doc

Status: built and deployed (https://public-money-tracker.onrender.com). Sections 1 to 5 are the original design and source survey; section 6 describes the pipeline as built; section 8 records the owner's decisions.
Sources last checked: 2026-12-24.

## 1. Goal

Aggregate public data for three governments — **Canada (federal)**, **Ontario**, **Toronto** — to show:

1. **Where taxpayer dollars go**, by sector (health, infrastructure, etc.), as fine-grained in time as each source allows.
2. **What politicians are paid and what they expense.**
3. **Signals of possible inefficiency** (flags for a closer look, not proof of waste).

## 2. Constraints that shape the design

- **Time granularity differs by level.** True monthly spending exists only federally. Ontario is quarterly at best. Toronto is annual budgets plus periodic variance reports (PDF). Transaction-level data (contracts, grants, purchasing cards) can be rolled up monthly at any level where it exists.
- **Spending belongs to governments and ministries, not individual politicians.** Links to individuals come from votes, who held which portfolio when, and personal office expenses.
- **Sector labels do not match across sources.** We need our own mapping table from each source's departments/programs to a common sector list. StatCan's function classification (CCOFOG) is the reference.
- **Transfers must not be double-counted** (e.g. federal health transfer to Ontario, then Ontario health spending).
- **Raw dollars mislead.** Adjust for inflation and population before comparing years.
- **Fiscal years differ.** Federal and Ontario run April–March; Toronto runs January–December.
- **Licences differ.** Most data is under an Open Government Licence; others have terms of their own, kept in `LICENCES` in `export/sources.py`.

## 3. Data sources

Verification legend:

- **API** — queried the portal's API directly; dataset exists with the listed files.
- **Page** — the page loads, but contents and download links were not inspected.
- **Search** — seen in web search results only.
- **Hand** — needs a manual check (see section 6).

Portal API bases:

- Federal: `https://open.canada.ca/data/api/3/action/` (CKAN)
- Ontario: `https://data.ontario.ca/api/3/action/` (CKAN)
- Toronto: `https://ckan0.cf.opendata.inter.prod-toronto.ca/api/3/action/` (CKAN)
- StatCan: `https://www150.statcan.gc.ca/t1/wds/rest/` (Web Data Service)

### 3.1 Federal

| Source | What it gives | Granularity | Format | Verified |
|---|---|---|---|---|
| StatCan table 10-10-0133 (Fiscal Monitor data) | Federal revenue, expenses, budgetary balance | Monthly, 2009-04 to 2026-09 | API | API |
| Finance Canada Fiscal Monitor | Same, with transfer detail | Monthly | HTML/PDF | Hand (page timed out) |
| GC InfoBase – Open Datasets (`a35cf382-690c-4221-a971-cf0fd189a46f`) | 49 files: spending by program, by vote, by standard object; transfer payments; authorities vs. expenditures 2011-12 onward; estimates 2013-14 to 2026-27; staffing; results indicators and targets | Annual | CSV | API |
| Proactive Publication – Contracts (`d8f85d91-7dec-4fd1-8055-483b77225d8b`) | 1.34M contracts over $10K | Per contract, dated | CSV, queryable API | API |
| Proactive Disclosure – Grants and Contributions (`432527ab-7aac-45b5-81d6-7597107a7013`) | 1.38M awards, including federal riding of recipient | Per award, dated | CSV, queryable API | API |
| Proactive Disclosure – Travel Expenses (`009f9a49-c2d9-4d29-a6d4-1a228da335ce`) | Ministers, staff, senior officials | Monthly updates | CSV/JSON | API |
| Proactive Disclosure – Hospitality Expenses | Same population | Monthly updates | CSV/JSON | API |
| CanadaBuys award notices (`a1acb126-9ce8-40a9-b889-5da2b1dd20cb`) | Award notices 2022-08 onward, legacy file before | Daily | CSV | API |
| CanadaBuys contract history (`4fe645a1-ffcd-40c1-9385-2c771be956a4`) | Contract history 2023-06 onward, legacy file from 2009 | Monthly | CSV | API |
| Infrastructure Canada Projects (`beee0771-dab9-4be8-9b80-f8e8b3fdfd9d`) | Project list with federal contribution | Per project | CSV/JSON | API; last modified 2025-07, may be stale |
| GC InfoBase, `programs_ftes.csv` | Full-time equivalents by program, actual and planned, 2011-12 to 2026-27 | Annual | CSV | API |
| Public Accounts of Canada | Payments by recipient and supplier, spending by type, 2002-03 to 2025-26; printed volumes | Annual | CSV, PDF | API |
| House of Commons Members' Summary of Expenditures | Per MP: Salaries, Travel, Hospitality, Contracts columns | Quarterly | CSV link on each quarter's page | Page + CSV link found |
| House of Commons detailed travel / hospitality / contract reports | Line items per MP | Quarterly | CSV | Search |
| MP base pay and additional salaries | Rate table (Library of Parliament ParlInfo "Salaries") | Per year | HTML | Page |
| Senate proactive disclosure | Senator expenses | Quarterly | HTML | Page |
| LEGISinfo (`parl.ca/legisinfo/en/bills/json`) | All bills and status | Live | JSON | API |
| House of Commons votes (`ourcommons.ca/members/en/votes/xml`) | Recorded votes | Per vote | XML | API |
| openparliament.ca API (`api.openparliament.ca`) | Bills, votes, MPs, debates | Live | JSON | API |
| Auditor General of Canada reports | Audit findings | Per report | HTML/PDF | Search |
| Parliamentary Budget Officer publications | Independent costings | Per report | HTML/PDF | Page |

Contract fields useful for inefficiency flags (confirmed present): `contract_date`, `contract_value`, `original_value`, `amendment_value`, `solicitation_procedure`, `limited_tendering_reason`, `number_of_bids`, `former_public_servant`, `ministers_office`, `vendor_name`, `owner_org`.

Note: the CanadaBuys datasets were restructured in March–April 2026; check current column layouts.

Owner decisions, 2026-12-24: every payee file is kept (each year from 2002-03, ten payees per program and year; 120 files, 9 MB), and the size is accepted. CanadaBuys is kept in raw and shown as a separate section of the Contracts page, never added to the disclosed contracts. The staff chart shows every year, with a note on the extreme ones.

### 3.2 Ontario

| Source | What it gives | Granularity | Format | Verified |
|---|---|---|---|---|
| Public Accounts: Detailed Schedule of Payments | Ministry payments to vendors and transfer recipients, 2014-15 to 2025-26 | Annual | CSV | API |
| Public Accounts: Ministry Statements and Schedules | Spending, revenue, assets by ministry and program (84 files) | Annual | CSV | API |
| Expenditure Estimates | What each ministry asks the legislature for, by program, 2016-17 to 2026-27; counts as the ministry statements do | Annual | HTML | Scrapy |
| Quarterly finances | Plan and newest forecast for the year under way, by ministry | Quarterly | HTML | Scrapy |
| FAO Expenditure Monitor | Unaudited spending vs. plan by ministry and program | Quarterly | PDF; spreadsheet download unconfirmed | Page; Hand for spreadsheet |
| Ontario Builds: key infrastructure projects | Projects by category | Quarterly updates | CSV | API |
| Public sector salary disclosure ("Sunshine List") | Everyone paid $100K+ | Annual, 1996–2020 on data.ontario.ca; 2021–2025 on ontario.ca via manifest | CSV/JSON | API to 2020; 2025 downloaded (404,922 rows) |
| Financial Information Return (FIR) | Every municipality's finances, including Toronto | Annual | data.ontario.ca copy stops at 2020; FIR site has open data by schedule and year | Page |
| Legislative Assembly (ola.org) data resources | MPP expenses, some CSV/JSON | — | — | Hand (site blocks scripted requests) |
| ola.org bills and votes | Bills and recorded votes since 1995 | Per bill/vote | HTML | Scrapy |
| MPP salaries | Set by statute; no dataset found | — | — | Hand |
| Auditor General of Ontario annual reports | Value-for-money audits | Annual | HTML/PDF | Page |

FAO scope widened in 2024-25 to include the broader public sector; earlier years are not directly comparable.

### 3.3 Toronto (open.toronto.ca)

| Source | What it gives | Granularity | Format | Verified |
|---|---|---|---|---|
| Budget – Operating Budget Program Summary by Expenditure Category | Budget by program and category, 2011 onward | Annual | XLSX | API |
| Budget – Capital Budget & Plan By Ward (10 yr Approved) | Capital projects by ward, through the 2026–2035 plan | Annual | XLSX | API |
| Operating and capital variance reports | Actual vs. budget by program | Several per year | PDF only | Search |
| Members of Toronto City Council – Voting Record | Every vote, 2006 to current term | Continuous | CSV/JSON/XML | API |
| Councillors' Constituency Services & Office Expense Reporting | Per-councillor office spending, 2008 onward | Quarterly | CSV/JSON | API |
| Council Business Travel Expenses | Per-councillor travel | Quarterly | CSV/JSON | API |
| Annual remuneration and expenses report | Council salaries and benefits (2025: councillor $170,588.60, mayor $231,635.04) | Annual | PDF | Search; no open dataset exists |
| Toronto Bids Awarded Contracts | Awarded contracts | Daily | CSV/JSON | API (catalogue search) |
| Toronto Bids Non-Competitive Contracts | Sole-source contracts | Monthly | CSV/JSON | API (catalogue search) |
| Consulting Services Expenditures | Consultant spending, 2012–2025 | Annual | XLSX | API |
| PCard Expenditures | Purchasing-card transactions | Monthly | CSV/JSON | API |
| Toronto Police Budget / Budget By Command | Police budget | Annual | CSV/JSON | API |
| Community Grants Allocations; incentive program recipients | Who receives grants and incentives | Annual / quarterly | CSV/JSON | API |
| Development charge revenues | Collected from developers less refunds, 2017 to 2022. Revenue, never spending | Monthly | XLSX | Browser |
| Toronto Auditor General reports | Audit findings | Per report | HTML/PDF | Page |

### 3.4 Cross-level

| Source | What it gives | Granularity | Verified |
|---|---|---|---|
| StatCan 10-10-0005 | Spending by function, consolidated governments, 2008–2025 | Annual | API |
| StatCan 10-10-0024 | Spending by function, by government component | Annual | API |
| StatCan 10-10-0017 | Provincial/territorial government finance | Annual | API |
| StatCan 10-10-0020 | Municipal and local government finance | Annual | API |
| CIHI National Health Expenditure tables | Provincial health spending by use of funds, 1975 onward | Annual, XLSX | Page |

### 3.5 Donations, lobbying, ethics and government expenses

Put in scope by the owner on 2026-12-24, for all three governments. Checked online the same day.

| Source | What it gives | Granularity | Format | Status |
|---|---|---|---|---|
| Elections Canada, contributions | Parties, riding associations, candidates, leadership and nomination contestants, 1993 on | Per contribution; weekly update | CSV (7 zip files, 330 MB) | In |
| Elections Ontario, contributions | The same for Ontario, 2014 on, for donors above $100 | Per contribution; nightly | CSV (zip) | Waits for written consent: its terms forbid scripts |
| Toronto campaign contributions | Candidates in the 2018 election | Per contribution | Zip | robots.txt; waits for the browser step |
| Federal lobbying registry | Registrations since 1996; contacts with officials since 2008 | Per registration and contact; weekly | CSV (zip) | Firewall; waits for the browser step |
| Ontario lobbyists registry | Active registrations: client, subjects, goals, ministries and members named | Per registration | Search form | In, first reading under way |
| Toronto lobbyist registry | Registrations and communications | Daily | XML (zip) | robots.txt; waits for the browser step |
| Federal ethics registry | Gifts, sponsored travel, recusals, orders, penalties, assets and debts | Per declaration | Search pages | In |
| Ontario MPPs' disclosure statements | Income sources, assets, gifts over $200, no amounts, 2005 on | Per member and year | Form | Not built |
| Ontario travel, meal and hospitality expenses | Ministers, parliamentary assistants, staff, senior public servants, 2009-10 on | Per claim | JSON, one file a year | In |

These sources name private people, and they invite conclusions the records do not support. Rules for using them:

- **No private donor is named or can be looked up.** The site is built around those who receive money or are lobbied, the organizations that lobby, and office-holders. Donors' names stay in schema raw, their addresses are not loaded, and nothing under `web/static/data` may hold either. Figures that rest on fewer than five contributions are hidden.
- **Lobbyists are not named** on the site: clients and organizations are. Staff and appointees in the ethics registry are counted, not named; elected members and ministers may be named. Declarations about private assets, debts and family stay in raw.
- **No cause is suggested.** A donation, a lobbying registration and a contract or grant are never put side by side as if one led to another. A link is "worth a closer look" at most, and says what the records show (who, when, how much) and what they do not (why, or whether anything followed). Timing alone is not shown as a finding.
- **Different things are not added.** Donations are private money, not spending. Lobbying has no dollar value. Gifts and trips are published without one. Each source has its own `basis`, or none.

## 4. Planned outputs

**Where the money goes**

1. Monthly federal spending timeline, with elections and changes of government marked.
2. Real per-capita spending by sector over time, per government.
3. Sector share of total spending (stacked area), per government.
4. Money flow diagram: federal → Ontario → Toronto transfers, then out to sectors.
5. Infrastructure project map: federal projects, Ontario Builds, Toronto ward capital.

**Politicians**

6. Pay and expense tables per MP, MPP and councillor, by quarter.
7. Voting scorecards on spending bills and budgets, with party-line agreement.

**Inefficiency flags**

8. Budget vs. actual by ministry/program: lapsed and overspent amounts.
9. Announced vs. delivered capital spending.
10. Sole-source share of contracts, by department and over time.
11. Contract growth after award (original vs. amended value).
12. Vendor concentration and consultant reliance.
13. Year-end spending spikes in contracts, grants and purchasing cards.
14. Results targets met vs. missed (federal).
15. Index of auditor findings by department and dollar amount, linked to the spending data.

All flags are labelled as prompts for a closer look; a sole-source contract or underspent budget can have a legitimate reason.

## 5. Suggested build order

1. Federal monthly series (StatCan API) and Toronto datasets — both have working APIs.
2. Federal contracts and grants — large but clean, and they drive most inefficiency flags.
3. Sector mapping table, using StatCan function categories as the reference.
4. Ontario Public Accounts and Sunshine List.
5. Politician pay and expenses; votes.
6. PDF-only sources (Toronto variance reports, FAO, auditor reports).

## 6. Pipeline

**Decision (2026-12-23): Scrapy is the download framework.** The original recommendation below was flat files plus a plain script; the owner chose Scrapy so that awkward sources (links built in the browser, per-quarter pages) share one polite, logged downloader. The storage layout and load step below are unchanged.

- Project: `tracker_scrapers/`, one spider per source, run with `uv run scrapy crawl <name>`.
- Settings: obeys robots.txt, 1-second delay, generic bot user agent, files skipped if already on disk.
- Files land in `data/raw/<source>/<subdir>/<original file name>`; each run writes a log of URLs, paths and checksums to `data/raw/_pulls/`.
- First spider: `ontario_sunshine` (Sunshine List 2021 onward, via the site's manifest `pssdfiles.json`).

Original recommendation, kept for context: flat files plus one pull script, run monthly.

Why: almost every source is a direct CSV/XLSX download or a JSON API (three CKAN portals and StatCan). Scrapy is built for crawling many HTML pages, and very little here needs that.

- **Pull script** (Python): a source list (name, URL or dataset id, format, refresh cadence) and one downloader that saves each file to `data/raw/<source>/<pull-date>/`. Raw files are kept unchanged so every number can be traced back.
- **Skip unchanged files**: CKAN reports a last-modified date per file; only re-download when it changes.
- **Load step**: clean each raw file into a tidy table and load it into a single local DuckDB (or SQLite) file for querying and charts. Federal contracts and grants are over 1.3M rows each, which is fine for DuckDB.
- **Schedule**: monthly via Windows Task Scheduler is enough. The fastest sources that matter are monthly; daily ones (Toronto bids, CanadaBuys) lose nothing by being pulled monthly since they are cumulative.
- **Exceptions that need more than a download**:
  - House of Commons expense pages: fetch the page per quarter, then follow its CSV link. A few lines of `requests` + HTML parsing.
  - PDF-only sources (Toronto variance reports, Toronto remuneration report, auditor reports): read with a language model through OpenRouter, plus manual review. See "PDF analysis" below. (FAO no longer needs this; it publishes an XLSX.)
  - ola.org: blocks scripted requests, so it would need a real browser (Playwright) or manual downloads. Decide after the manual check in section 7.

### PDF analysis (OpenRouter)

Built 2026-12-24 as the package `analysis/` and the pipeline step `analyze`; how to run it is in `README.md`. No document has been sent to a model yet: there was no key, and the formats below are not confirmed.

How it works:

- **What is read** is listed in `analysis/documents.yaml`: families of documents, each with a type. A type is a prompt (`analysis/prompts/<type>.md`) and an output format (`analysis/schemas/<type>.json`).
- **Text first, on this machine.** pypdfium2 reads the text layer. It was chosen over pypdf and pdfplumber because it also draws pages as images, which reading scans needs, and over PyMuPDF because its licence is permissive (BSD/Apache, not AGPL). It has wheels for Python 3.14 on Windows.
- **Images only where needed.** A page goes to the OCR model if it has no text layer, or one that is gibberish.
- **Parts.** A document is sent in parts of about 10,000 tokens (some 15 pages), so that a long list of figures fits in the answer. A part whose answer is cut off is sent again in halves.
- **Checks.** Every answer must fit the schema. Every record needs a quote that is on its page, and the number must be in the quote. A failed answer is asked for again, then put to a stronger model, then set aside for review.
- **Origin.** Each result keeps the file's checksum, prompt version, models, time, tokens and cost; each record its page, quote and model.
- **Apart from the data.** Results are loaded into `core.document_*` with a basis of their own, never into spending.

What the checks cannot see: whether the model understood the sentence, and what it left out. For a scanned page, the quote is checked against the OCR model's reading, not the image.

#### Measured on 2026-12-24

The text of 3,399 PDFs (87,633 pages) and of the 4,021 web pages of Ontario bills was read on this machine. Pages are counted and tokens estimated from the text. Costs come from the price table and assumed answer lengths, with the first choices below. "Expected" assumes that 5% of the text also goes to the stronger model; "high" assumes 20%, and answers twice as long.

| Family | Files | Pages | With text | Need OCR | Million tokens | Low | Expected | High |
|---|--:|--:|--:|--:|--:|--:|--:|--:|
| Toronto variance reports | 53 | 1,892 | 99.7% | 5 | 1.20 | $0.10 | $0.58 | $2.78 |
| Toronto council pay and expenses | 30 | 1,050 | 94.7% | 54 | 0.48 | $0.06 | $0.30 | $1.43 |
| Ontario members' expenses | 11 | 172 | 83.1% | 28 | 0.09 | $0.02 | $0.07 | $0.32 |
| Auditor General of Canada | 142 | 4,976 | 96.7% | 143 | 2.28 | $0.21 | $0.94 | $3.68 |
| Auditor General of Ontario | 1,288 | 37,716 | 99.3% | 156 | 27.36 | $1.94 | $9.53 | $38.51 |
| Auditor General of Toronto | 696 | 15,183 | 98.4% | 237 | 6.83 | $0.60 | $2.85 | $11.18 |
| Parliamentary Budget Officer | 826 | 12,937 | 98.6% | 168 | 5.67 | $0.53 | $2.69 | $11.15 |
| Ontario budgets and fall statements | 21 | 5,176 | 95.8% | 163 | 2.14 | $0.19 | $0.82 | $3.48 |
| **Read by default** | **3,067** | **79,102** | **98.5%** | **954** | **46.05** | **$3.65** | **$17.79** | **$72.53** |
| Fiscal Monitor (only when named) | 320 | 3,294 | 99.4% | 19 | 1.81 | $0.15 | $0.75 | $3.21 |
| Public Accounts of Canada (only when named) | 12 | 5,237 | 100.0% | 0 | 3.87 | $0.26 | $1.29 | $5.74 |
| Ontario bills (only when named) | 4,021 | 4,021 | 100.0% | 0 | 48.60 | $3.39 | $16.45 | $61.67 |

Of the $17.79, one reading of everything by the extraction model is $4.14 and OCR is $0.26. Some $13 is the stronger model, so how often it is needed decides the bill; a first small run will show that. Five Inuktitut editions of federal audits are skipped, because the English ones are read. About a third of the pages needing OCR are first or last pages, many of them covers.

#### Choice of models

Read on 2026-12-24 from OpenRouter's public list (`https://openrouter.ai/api/v1/models`, and `/endpoints` for the candidates) and its pages on PDF inputs, structured outputs, provider routing, prompt caching, batches, limits and errors. Prices are US dollars per million tokens, in / out. The scores are Artificial Analysis' legal and finance indexes as that list repeats them, higher is better; they are not a test of our task. Every model here takes images and supports JSON-schema output.

| Job | First choice | Second choice |
|---|---|---|
| OCR of pages without text | `mistralai/mistral-5-nano`, page as image | OpenRouter's `mistral-ocr` engine, made for scans, $2 per 1,000 pages (`ocr_method` in the config) |
| Extraction | `mistralai/mistral-5-nano`, 0.042 / 0.12, legal 41, finance 49 | `anthropic/claude-haiku-5.5`, 0.10 / 0.50, legal 40, finance 45 |
| Parts that fail twice | `google/gemini-helium`, 1.50 / 7.50, legal 63, finance 64 | `anthropic/claude-sonnet-5.6`, 2 / 10, legal 64, finance 67 |

- `deepseek/deepseek-v4.1-flash-1214` (legal 41, finance 47) is listed at 0.012 / 0.12, but that is the cheapest of some 60 providers; most ask 0.075 / 0.30 or more, and they run it at different precision. It is the third candidate in the comparison.
- `mistral-5-nano` came out on 2026-12-17, `gemini-helium` on 2026-12-18 and `claude-sonnet-5.6` on 2026-12-21, so little is known of them in use.
- No OCR scores were found on OpenRouter. `python -m analysis eval` measures it: it reads back pages whose text is known.
- Half-price batches exist for some models, not for `mistral-5-nano`. They are not built: the saving would be a few dollars.
- `claude-haiku-5.5` costs five times as much for a request of 100,000 tokens or more, one more reason for small parts.

#### Output formats: draft v0, pending confirmation

The full formats are in `analysis/schemas/`. Every record also has `page`, `quote` and, for an amount, the number as printed and its unit.

| Type | One record is | Main fields |
|---|---|---|
| `variance_report` | a printed row | organization, program, measure, period end, budget, actual, variance, reason |
| `pay_and_expenses` | an amount for an elected member | person, district, label, period, amount |
| `audit_report` | a finding or recommendation | organization, program, finding, response, amount and what it is |
| `financial_report` | an amount | label, kind (actual, planned, forecast, estimate, change), organization, program, period, amount |
| `bill` | an amount in the bill | section, label, kind (authorizes spending or borrowing, tax or fee, fine), amount; and what the bill does to public money in a sentence |

All have a summary in plain language. Differences from the first draft: the auditor's name, title and date come from the download log, not the model; `sector` is left to our own sector map; recommendations and the audited body's response were added.

Questions for the owner:

1. Are these five types and their fields right? Anything missing, such as the sector, or a rating of how serious a finding is?
2. Dollars or millions? As built, the number is kept as printed with its unit, and the loader works out dollars.
3. Should the pay reports be read at all, given that they name people? They are limited to elected members.
4. How much detail from budgets and accounts: every amount that says something on its own (as built), or only the main totals?
5. Is a summary per document enough, or also one per chapter for annual reports of hundreds of pages?

Changing a prompt or a format makes every document of that type be read, and paid for, again. So settle these on a small sample first.

Revisit Scrapy only if ola.org or the auditor sites turn out to need crawling hundreds of pages.

## 7. Open items needing a manual check

Tracked with links in `TODO.md`. Since this list was written, items 3 and 5 were resolved: the House of Commons "Salaries" column is Members' employees' salaries (not the MP's own pay), and the FAO publishes an XLSX of spending by ministry and program with each report. For item 4, the 2021–2025 Sunshine List pages exist on ontario.ca with a script-driven CSV download button.

1. **ola.org** refuses scripted requests (HTTP 403). In a browser, confirm what the data resources page offers (MPP expenses, votes, bills) and in what format.
2. **MPP salaries**: find where current MPP pay is published.
3. **House of Commons "Salaries" column**: confirm whether it is the MP's own pay or their staff's salaries.
4. **Sunshine List 2021–2025**: confirm where the CSV downloads are on ontario.ca.
5. **FAO Expenditure Monitor**: confirm whether a program-level spreadsheet is offered alongside the PDF.
6. **Fiscal Monitor page on canada.ca** failed to load from this machine; low priority since the StatCan table carries the monthly data.
7. **Infrastructure Canada Projects**: last modified July 2025; confirm whether a newer project list exists under Housing, Infrastructure and Communities Canada.
8. **CIHI**: confirm the direct download link for the health spending tables.
9. **Senate, PBO, Ontario and Toronto auditors general**: pages load; nothing structured confirmed, so assume scraping or manual indexing.

## 8. Decisions by the owner

What the owner has decided, so that the code and the site can be read against it. Open questions are in `TODO.md` ("Needs the owner"). All dated 2026-12-24 unless a date is given.

### Standing rules

- **Completeness**: every possible source is covered; what cannot be fetched is logged in `ACCESS_LOG.md` with what would unlock it.
- **Every step is incremental and can be regenerated** (`pipeline.py`): pulls, browser fetches, PDF reading, loading, exports.
- **No one-offs**: every part of the site is clean and extendable. New figures, charts and pages go through the shared registries and components.
- **Small public data is committed** with the code: the exported aggregates and the inventory of source files.
- **Spiders obey robots.txt** and each site's delays. A real browser fetches a blocked file only for a dataset the owner has approved (`browser: true` in `sources.yaml`).

### Sources

| Decision | Detail |
|---|---|
| Browser fetching approved | Toronto open data files under the portal's blocked path (operating and capital budgets, community grants, consulting, councillor office expenses, development charge revenues, the City's provincial return); the federal infrastructure project list; CanadaBuys award notices and contract history |
| Put in scope | Political donations, lobbying registries, the federal ethics registry, Ontario travel and hospitality expenses (section 3.5) |
| CanadaBuys kept | Raw tables, plus one section of its own on the Contracts page. Never added to the disclosed contracts. Valued standing offers stay in |
| Restrictive or unclear terms | Keep showing the figures as they are (CIHI and the Library of Parliament included). The site is non-commercial, which several terms require |

### Figures

| Decision | Detail |
|---|---|
| Personnel spending per full-time equivalent | Every year is shown; extreme years are named and explained in a note, not hidden |
| Who was paid | Every year from 2002-03, ten payees per program and year; 9 MB of lazily loaded files accepted |
| CanadaBuys overlap | Printed as a range from strict to loose matching, worked out at each export |
| "Worth a closer look" summary | Names the top items of each signal, each under its rule and ordinary reason |

### The site

| Decision | Detail |
|---|---|
| Name and identity | "Canada Public Money Tracker"; a maple leaf mark; the flags of Canada and Ontario; one preview image for shared links. It must not look like a government site, and says it is independent and non-commercial |
| Hosting | Render static site, built from `web/`, redeployed on each push to `main` |
| Open to contributions | Every page links to the repository; `CONTRIBUTING.md` for people, `AGENTS.md` for coding agents; issue and pull-request templates |
| Open to programs | `llms.txt`, `llms-full.txt` (up to 600 KB), `data/index.json`, `schema/`, `summaries/*.md`, a sitemap |

### PDF analysis

| Decision | Detail |
|---|---|
| Service | OpenRouter, with the prompts and formats kept in the repository |
| Figures | Every important figure from every document type, budgets included, so numbers can be recovered without paying to read again |
| Summaries | One per document and one per section |
| Council pay reports | Read: they name elected members, who hold public office |
| Budget | US$25 for all runs together |
| Models | Not chosen yet: to be settled by published benchmarks and the project's own comparison run on its documents |
