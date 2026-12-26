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
| StatCan 10-10-0147, 0172, 0016, 0019, 0022, 0023 | Revenue, costs, interest, assets and debt of all governments together and of each kind of public body, 1990 or 2007 on | Annual | API |
| Finance Canada, Fiscal Reference Tables | Federal revenue, costs, interest and debt since 1966-67, provinces since 1990-91, from their audited accounts | Annual, XLSX | Scrapy |

**Money outside department spending** (added 2026-12-25). What tax breaks cost, debt, Crown corporations, taxes owed or written off, losses, property tax, reserves and school boards do not fit `core.spending`: they are other measures, and part of them is the same money seen from another side. They are in `core.finances`, where every row says which statement it is a line of, whether it is a flow or a balance, whether it is a total of other rows, and its `basis`. Claims, court awards and goodwill payments are loaded without the names of those paid.

### 3.5 Donations, lobbying, ethics and government expenses

Put in scope by the owner on 2026-12-24, for all three governments. Checked online the same day.

| Source | What it gives | Granularity | Format | Status |
|---|---|---|---|---|
| Elections Canada, contributions | Parties, riding associations, candidates, leadership and nomination contestants, 1993 on | Per contribution; weekly update | CSV (7 zip files, 330 MB) | In |
| Elections Ontario, contributions | The same for Ontario, 2014 on, for donors above $100 | Per contribution; nightly | CSV (zip) | Held (2026-12-25): loaded for analysis, not published until it consents in writing |
| Toronto campaign contributions | Candidates for council and school boards in the 2018 election, and advertisers | Per contribution | Zip of workbooks | In, by the browser step |
| Federal lobbying registry | Registrations since 1996; contacts with officials since 2008 | Per registration and contact; weekly | CSV (zip) | Its firewall stops the browser step too: saved by hand by the owner and loaded (2026-12-25). On no page yet |
| Ontario lobbyists registry | Active registrations: client, subjects, goals, ministries and members named | Per registration | Search form | In, first reading under way |
| Toronto lobbyist registry | Registrations since 2008, and every contact with an office-holder: date, office, title, how | Daily | XML (zip) | In, by the browser step |
| Federal ethics registry | Gifts, sponsored travel, recusals, orders, penalties, assets and debts | Per declaration | Search pages | In |
| Ontario MPPs' disclosure statements | Income sources, assets, gifts over $200, no amounts, 2005 on | Per member and year | Form | Not built |
| Ontario travel, meal and hospitality expenses | Ministers, parliamentary assistants, staff, senior public servants, 2009-10 on | Per claim | JSON, one file a year | In |

These sources name private people, and they invite conclusions the records do not support. Rules for using them:

- **No private donor is named or can be looked up.** The site is built around those who receive money or are lobbied, the organizations that lobby, and office-holders. Donors' names stay in schema raw, their addresses are not loaded, and nothing under `web/static/data` may hold either. Figures that rest on fewer than five contributions are hidden.
- **Lobbyists are not named** on the site: clients and organizations are. Staff and appointees in the ethics registry are counted, not named; elected members and ministers may be named. Staff whom lobbyists contacted are counted under their office, and those of a council member under that member; their names stay in raw. Declarations about private assets, debts and family stay in raw.
- **No cause is suggested.** A donation, a lobbying registration and a contract or grant are never put side by side as if one led to another. A link is "worth a closer look" at most, and says what the records show (who, when, how much) and what they do not (why, or whether anything followed). Timing alone is not shown as a finding.
- **A name is shown only if it is an organization's** (`export/private.py`), wherever a register or an expense report names who gave or was paid: it says so ("Inc.", "University"), or it is a well-known company of `ingest/seeds/known_organizations.csv`, or it is a vendor in the governments' own lists and has a word of trade in it and no initial or common first name. What people are called is read from Ontario's salary list. Someone who works under their own name stays hidden, and so does any company that could be taken for a person, unless the register itself says that it is a corporation or an association.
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

### APIs

Surveyed on 2026-12-25. Every official API found, with its limits, terms and robots.txt, is in `apis.yaml`, and `tests/test_apis.py` checks that each one marked as used names a real source. It is a file of its own because `sources.yaml` lists only what the spiders fetch, one section per spider.

**A file or an API?** Whole files stay the rule. The loaders read whole tables, and no portal here gives its rows a date of change, so asking for "what is new" would miss amended and withdrawn records. An API is used for one of three things:

1. **To know what changed.** One request to Statistics Canada gives the release and correction time of every table, and only newer tables are fetched. Release times are Eastern; the spider adds five hours all year, so that at worst a table is fetched once more than needed.
2. **For what no file holds.** The sponsor of a federal bill is only in the bill's own file at LEGISinfo, which also has the right dates: the lists shift them by the hours between Ottawa and UTC. Interest rates come from the Bank of Canada.
3. **To get round a blocked page by an official way.** Toronto's council meeting system refuses scripts, but the City publishes its meeting dates and declared conflicts as open data.

**Dating Toronto's council votes.** An agenda item such as 2016.EX16.25 names the 16th meeting of the body coded EX. If that body took the vote, the meeting schedule gives the date. If City Council voted on a committee's item, the vote is placed at the first council meeting that ends after the committee's. `raw.toronto_item_meetings` keeps the two apart in `basis`, because the second is an inference: an item can be put off. `core.votes` keeps them apart too: `vote_date` for the first, `likely_date` for the second, which the site always calls likely. Checked against the votes that do carry a date, the first was right for all 4,109 and the second for 962 of 988; most of the 26 misses are from 2020. A meeting can last several days, so the table gives a first and a last day.

**Interest rates are context.** They say what new federal borrowing costs, not what the debt already issued costs, so they are never multiplied by a debt to estimate interest.

### PDF analysis (OpenRouter)

Built 2026-12-24 as the package `analysis/` and the pipeline step `analyze`; how to run it is in `README.md`. The owner confirmed the output formats and the budget the same day, and added to them on 2026-12-25 (v2). No document has been sent to a model yet: there is no key.

How it works:

- **What is read** is listed in `analysis/documents.yaml`: families of documents, each with a type. A type is a prompt (`analysis/prompts/<type>.md`) and an output format (`analysis/schemas/<type>.json`).
- **Text first, on this machine.** pypdfium2 reads the text layer. It was chosen over pypdf and pdfplumber because it also draws pages as images, which reading scans needs, and over PyMuPDF because its licence is permissive (BSD/Apache, not AGPL). It has wheels for Python 3.14 on Windows. A page with a table is put together from the position of each letter, so that columns stay in line and an empty cell shows as empty.
- **Each page once.** A page that several files of a family hold is read in the shortest of them.
- **Images only where needed.** A page goes to the OCR model if it has no text layer, or one that is gibberish.
- **Parts.** A document is sent in parts of at most 12,000 tokens of text (some 20 pages of prose), or fewer where there are many figures: the numbers and rows of each page are counted first, so that a dense table gets a request of its own and its answer fits. An answer that is cut off is asked for again in halves.
- **Sections.** Section headings come from the PDF's bookmarks where it has them, otherwise from the headings on the page, otherwise one per part. The parts of a section are joined into one summary, and the sections' summaries into the document's.
- **Checks.** Every answer must fit the schema. Every record needs a quote that is on its page, and the number must be in the quote. A failed answer is asked for again, then put to a stronger model, then set aside for review.
- **Completeness.** The amounts printed on the pages are counted without a model, and each result says how many are in no record. An answer that holds fewer than 60% of them is asked for once more.
- **Origin.** Each result keeps the file's checksum, prompt version, models, time, tokens and cost; each record its page, quote and model.
- **Apart from the data.** Results are loaded into `core.document_*` with a basis of their own, never into spending.

What the checks cannot see: whether the model understood the sentence, and small numbers left out of tables (the count takes in only those with a dollar sign, a thousands separator or a word such as "million"). For a scanned page, the quote is checked against the OCR model's reading, not the image. So every scanned page is read a second time by a model from another maker (`ocr_check`), and records with a number on which the two differ are marked `in_doubt`.

#### Measured on 2026-12-25

The text of 3,406 PDFs and of 4,029 web pages was read on this machine. Pages are counted. Tokens and amounts are estimated from the text, and so is the cost: what an amount takes in an answer, and how often an answer fails, is assumed. "Low" assumes that no part needs the stronger model, "expected" that 5% of the text does, "high" 20%. Prices are the regular ones; the last column is at the promotional price in force until 2026-12-31.

| Family | Files | Pages to read | With text | Need OCR | Thousand amounts | Low | Expected | High | Expected now |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| Toronto variance reports | 53 | 1,892 | 99.7% | 5 | 76 | $1.52 | $5.29 | $21.71 | $4.10 |
| Toronto council pay and expenses | 38 | 1,058 | 94.8% | 54 | 35 | $0.75 | $2.56 | $10.43 | $1.98 |
| Ontario members' expenses | 11 | 172 | 83.1% | 28 | 17 | $0.28 | $0.96 | $3.94 | $0.75 |
| Auditor General of Canada | 143 | 4,979 | 96.6% | 144 | 15 | $0.87 | $2.37 | $8.40 | $1.80 |
| Auditor General of Ontario | 1,288 | 27,479 | 99.0% | 156 | 180 | $7.45 | $22.42 | $84.65 | $17.08 |
| Auditor General of Toronto | 702 | 15,099 | 98.4% | 247 | 43 | $2.71 | $7.32 | $25.88 | $5.53 |
| Parliamentary Budget Officer | 826 | 12,833 | 98.7% | 166 | 154 | $3.78 | $11.97 | $46.89 | $9.19 |
| Ontario budgets and fall statements | 21 | 5,176 | 95.8% | 163 | 56 | $1.41 | $4.64 | $18.60 | $3.59 |
| **Read by default** | **3,082** | **68,688** | **98.3%** | **963** | **577** | **$18.77** | **$57.54** | **$220.50** | **$44.01** |
| Fiscal Monitor (only when named) | 320 | 3,284 | 99.4% | 19 | 161 | $3.03 | $10.76 | $44.55 | $8.35 |
| Public Accounts of Canada (only when named) | 12 | 5,225 | 100.0% | 0 | 318 | $5.56 | $20.08 | $83.81 | $15.60 |
| Ontario bills (only when named) | 4,021 | 4,021 | 100.0% | 0 | 56 | $10.11 | $22.63 | $66.68 | $16.50 |

**The default set is expected to cost more than the $25 cap,** which is unchanged, so runs stop when it is reached. Families are read in the order of `analysis/documents.yaml`, newest documents first. Of the $57.54:

- $29.93 is the stronger model, for an assumed 5% of the text: the least certain part. With `claude-haiku-5.5` at medium effort in that job the total is $30.11, or $16.58 at today's prices; whether it is good enough there is for `eval` to show.
- $21.75 is reading everything once, and $3.26 asking again.
- $1.47 is joining summaries, $0.57 is OCR and $0.55 the second reading.

**A first stage inside the cap:** comparing the models ($3.70), then the Toronto variance reports, council pay and Ontario members' expenses ($6.83 expected at today's prices, $8.81 after), then the Auditor General of Canada ($1.80, or $2.37 after). Together about $12 now, or $15 after.

10,579 pages are left out because another file has them, and five Inuktitut editions of federal audits because the English ones are read.

#### What the documents contain

On 2026-12-25 five to ten documents of each family were looked at before any paid run: the oldest, newest, longest, a scanned one, one full of tables and some in between. "In" means that v2 records it now, because leaving it out would mean paying to read the documents again. "Waiting" needs the owner's word.

| Family | What it holds | In v2 | Waiting |
|---|---|---|---|
| Toronto variance reports | Operating: budget, actual and variance by program, to date and to year end, with a reason in prose (`operating-2025-09-30-report`, p. 1). Capital: hundreds of projects with this year's budget and spending, the whole project's budget and spending, status and reason for delay (`capital-2025-06-30-dashboard`, p. 4). Budget changes, donations and reserve transfers | capital projects as records of their own; whether the report calls a variance favourable; how signs are to be read; whether a row is a total | donor names (`operating-2018-12-31-report`, p. 18); ward of a project |
| Toronto council pay | One summary row per member, then an appendix per kind of expense, trips with place, dates and who paid (`backgroundfile-286509`, pp. 1 and 20), and pay of appointees who are not members (p. 40) | trip or event; who paid | pay of appointees: they are not elected, so they are left out |
| Ontario members' expenses | Two tables: travel and accommodation, office and staff, one row per member with many empty cells (`2025-2026-individual-members-expenditures`, p. 2) | columns kept in line, so that an empty cell is not filled with the next number | points used for travel |
| Auditor General of Canada | Numbered paragraphs and recommendations (1.33), each with "Agreed" and a completion date (`parl_cesd_202204_01_e`, p. 34); special examinations rate each practice against criteria (`32-se-202612-canadian-museum-nature`, p. 12); period audited (`parl_oag_202402_01_e`, p. 30) | number, answer, target date, period audited, overall rating, type of audit, seriousness, sector | contractors named in findings; the size of audit samples; criteria |
| Auditor General of Ontario | Whole annual reports and the same chapters one by one; "RECOMMENDATION 2" and the ministry's response (`AR_mgmtaggregates_en23`, p. 20); follow-ups with a status per action (`3-05FU-PAC_Tarion_en23`, p. 2); project costs then and now (`pa_SRSS_en26`, p. 3); spending above what was approved (`v1_ex4en18`, p. 1) | the same as above, status of earlier recommendations and the report they are from; pages in two files are read once | timelines of decisions (`pa_SRSS_en26`, p. 72) |
| Auditor General of Toronto | Recommendations with "Agree" or "Disagree" and an action plan (`backgroundfile-288962`, p. 35); status reports on hundreds of recommendations, some only reported by management and "not verified by the AGO" (`backgroundfile-168544`, p. 6); estimated savings; work plans and budgets of the office | who says that a recommendation was carried out; the rest as above | hotline complaint counts by year |
| Parliamentary Budget Officer | Two-page costing notes: the bill or measure, cost by year for five years, and how to read the sign (`LEG-2324-003-S`, p. 1). The sign was turned around over time: in 2016 a negative number is a cost (`LIBARC-1617-302`, p. 1), in 2023 a positive one | the bill or measure costed; how signs are to be read; estimate or forecast | how uncertain the estimate is, and why |
| Ontario budgets | Outlook tables by year marked Actual, Interim, Plan and Outlook (`2016-ontario-budget-en`, p. 300); project lists in prose; economic assumptions | interim as a kind of its own; revenue, spending, balance, debt and interest told apart; economic assumptions | completion dates and beds or places promised per project (`2026-ontario-budget-en`, p. 150) |
| Fiscal Monitor | The same tables every month since 1996 (`F12-4-2010-6-eng`, p. 4) | as budgets | nothing: the figures are already loaded from data |
| Public Accounts of Canada | Statements, notes and tables by department (`2026-vol3-eng`, p. 200) | as budgets | losses of public money and property, and claims against the Crown, as lists of their own (`2026-vol3-eng`, pp. 140 and 219) |
| Ontario bills | Explanatory note, sponsor, status, then the text. A third hold an amount, mostly fines | unchanged | sponsor, status and the acts a bill changes; not read by default |

To join records to the rest of the database: names of ministries and departments are kept as printed and can be matched with `ingest/seeds/organizations.csv`; `reference` holds the number of a project, contract, bill, vote or reserve where one is printed, which is seldom; members' names and ridings match the expense tables.

**What the reading of the text got wrong, and now does not.** A PDF's own text drops the empty cells of a table and can give a table column by column, so that nobody could tell which column a number is from. Pages with tables are now put together from the position of each letter, with the columns in line. And 30% of the text of the Auditor General of Ontario was there twice, in a whole annual report and in its chapters: each page is now read once, in the shorter file.

**Seriousness** is `high`, `medium`, `low` or `not_stated`. It is the auditor's own rating where there is one ("high priority", "significant deficiency", "unsatisfactory"). Otherwise it follows from a fact on the page: harm or a safety risk, a broken law, $10 million or more lost or over budget, or a problem reported before and not fixed is high; a broken policy or a smaller amount is medium; poor records alone are low. The deciding words are copied, and a rating whose words are not on the page is taken back. The full rule is in `analysis/prompts/audit_report.md`. **Sector** is one of the project's own twelve, read from `ingest/sectors.py`.

#### Choice of models

Not chosen yet: the owner decides, after `python -m analysis eval`. Below is what is published, read on 2026-12-24. Prices are US dollars per million tokens, in / out, without promotions, from OpenRouter's [list of providers per model](https://openrouter.ai/api/v1/models).

| Job | Configured | Suggested by the research | Second |
|---|---|---|---|
| OCR of pages without text | `mistralai/mistral-5-nano`, 0.084 / 0.24 | `meta/muse-ember-1.1`, 0.07 / 0.35 | the `mistral-ocr` engine, $2 per 1,000 pages |
| Extraction | `mistralai/mistral-5-nano` | the same | `meta/muse-ember-1.1` |
| Parts that fail twice | `google/gemini-helium`, low effort, 1.50 / 7.50 | the same, at medium effort | `anthropic/claude-sonnet-5.6`, 2 / 10 |

What the tests say. None is of our documents, and the first two are run by a company that sells a document parser, though not any of these models:

- **OCR**, [ParseBench 2](https://www.llamaindex.ai/blog/introducing-parsebench-v2) by LlamaIndex, scores of December 2026, text / tables out of 100: Muse Ember 1.1 91.0 / 90.9, Claude Haiku 5.5 89.5 / 83.6, Mistral OCR 4.1 85.2 / 81.8. **No OCR score was found for Mistral 5 Nano**, Gemini Helium or Claude Sonnet 5.6, which came out in the last two weeks.
- **Extraction to a JSON schema**, [ExtractBench](https://github.com/run-llama/ExtractBench) by LlamaIndex, 2026-12-21: Mistral 5 Nano 91.6 at high effort, and 45.3 on documents over 50 pages, where it left records out rather than made them up. That is why documents are sent in parts. No score at low effort, which is configured, and none for Haiku 5.5. Muse Ember was only tested inside an agent, which cannot be compared.
- **Poor scans**, [OpenRouter](https://openrouter.ai/blog/insights/best-ocr-model/), 2026-11-10, eight made-up pages: the `mistral-ocr` engine got 258 of 264 values, Haiku 5.5 253, GPT-6 Luna 232. Some models wrote plausible values that were not on the page. Comparing two models from different makers showed 34 of 35 wrong words. OpenRouter sells access to all of them.
- **Long documents**, [GDP.pdf](https://artificialanalysis.ai/evaluations/gdp-pdf) by Artificial Analysis, which sells none of them: Mistral 5 Nano 45.6 at its highest effort, Gemini Helium 42.0 at medium, Claude Sonnet 5.6 40.2 at medium. A dearer model is not clearly better at this.
- The makers' own claims were left out where someone else had tested the same thing.
- Not found: English and French on one page, and any score for `deepseek-v4.1-flash-1214` in OCR or extraction.

Practical points:

- **Mistral 5 Nano is at half price until 2026-12-31**, 22:59 UTC. The ceiling sent with each request is the regular price, so requests go on working afterwards. `python -m analysis prices` warns when only a promotion fits a ceiling.
- **Providers that keep prompts or train on them are allowed** (`data_collection: allow`), as the owner decided on 2026-12-25 because the documents are public. That admits Mistral's cheapest tier; the one that does not train on prompts costs 0.105 / 0.30.
- `deepseek/deepseek-v4.1-flash-1214` is sold by some 60 providers at different prices and precision, so its answers vary.
- Half-price batches exist for some models, not for Mistral 5 Nano or Muse Ember. They are not built.
- The comparison run draws most of its OCR pages from their text, which makes them cleaner than any scan. So it also reads twelve real scans, whose 1,129 numbers are in `analysis/scans.yaml`. An assistant typed them in from the page images, and the rows of the tables were checked against their printed totals. The owner should spot-check some.
- The research and this page were written by a Claude model, so doubt what it says for Claude models. None is a first choice here.

#### Output formats: v2

The full formats are in `analysis/schemas/`, and the rules for what to record in `analysis/prompts/_rules.md`. Every record has `page` and `quote`; every number is kept as printed, with its unit, and the loader works out dollars.

| Type | Records | Main fields |
|---|---|---|
| all types | a section | heading, first and last page, summary |
| all types | a sentence or table row with amounts | label, organization, program, category, whether it is a total, reference number, and for each number: what it measures, kind (actual, interim, planned, forecast, estimate, change), period, amount, unit |
| `variance_report` | also a printed row of budget against actual | organization, program, measure, period end, budget, actual, variance, whether it is called favourable, reason |
| `variance_report` | also a capital project | project, group, budget and spending for the year and for its whole life, status, reason for delay |
| `pay_and_expenses` | rows as above, by member | person, district, trip or event, who paid |
| `audit_report` | also a finding or recommendation | number, organization, program, sector, finding, seriousness and the words it rests on, answer, response, target date, status of an earlier recommendation and who says so, main amount and what it is |
| `bill` | rows as above, by provision | section, kind (authorizes spending or borrowing, tax or fee, fine); and what the bill does to public money in a sentence |

Facts about the whole document are kept too: for audits the type, the period audited and the overall rating; for reports of the Parliamentary Budget Officer the bill or program costed; and how signs are to be read.

The owner confirmed v1 on 2026-12-24. The seriousness and sector of a finding were asked for on 2026-12-25; the other new fields come from looking at the documents (above). Together the new fields add about $5 to the expected cost.

What the owner decided, and how it is built:

1. **Every important figure, from every type**, so that numbers can be recovered without paying to read again. That is every dollar amount in a table (all rows and columns, earlier years included), in the text and in notes; and staff positions, counts and percentages that stand with a dollar amount or carry a finding. Left out are page numbers, dates, contents pages, made-up examples and repeats.
2. **A summary per section as well as per document.**
3. **Council pay reports are read**, those of 1998 and 1999 published as web pages included. They are limited to elected members.
4. **Each finding has a seriousness and a sector.**
5. **US$25 for all runs together.**
6. **The models are compared, and the scans read twice, before the full run.** `run` refuses until `eval` has been done.

Still open:

- Which models.
- What to do about the expected cost being above the cap: read fewer documents, use a cheaper stronger model, or raise it.
- The fields listed as waiting above, and whether the $10 million line for a serious finding is right for a city as well as for a country.

Changing a prompt or a format makes every document of that type be read, and paid for, again. So look at a small first run before the rest.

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
- **Working notes stay local** (2026-12-26): findings, one-off scripts, logs and screenshots are kept in `scratch/` for later use, and git ignores it. It holds held data, so nothing in it is committed or published. A script worth sharing is built into the shared structure instead.

### Sources

| Decision | Detail |
|---|---|
| Browser fetching approved | Toronto open data files under the portal's blocked path (operating and capital budgets, community grants, consulting, councillor office expenses, development charge revenues, the City's provincial return); the federal infrastructure project list; CanadaBuys award notices and contract history. **2026-12-25**: Toronto's lobbyist registry (2) and 2018 campaign contributions (2), Toronto's paramedic files (8), the TTC's ridership since 1985 (1), and the federal Community-Building Fund's file and two pages on what federal transit funds give each city |
| Federal lobbying files (2026-12-25) | The owner saves the four files by hand, because the site's check for robots stopped the browser step too and we do not try to get around one. `by_hand: true` in `sources.yaml` marks such a dataset, and `pipeline.py by_hand` says what to save and records it. **2026-12-26**: saved, loaded and checked against the Commissioner's data dictionaries. No page shows them yet (`TODO.md`) |
| Put in scope | Political donations, lobbying registries, the federal ethics registry, Ontario travel and hospitality expenses (section 3.5) |
| CanadaBuys kept | Raw tables, plus one section of its own on the Contracts page. Never added to the disclosed contracts. Valued standing offers stay in |
| Restrictive or unclear terms | Keep showing the figures as they are (CIHI and the Library of Parliament included). The site is non-commercial, which several terms require |
| Four publishers that ask for written consent (2026-12-25) | Elections Ontario, Metrolinx, the TTC and Ontario Health. The owner decided to fetch for local analysis now, and to draft requests for consent later. Nothing derived from them is published until the consent is on record. That is enforced, not only noted: `held: true` in `sources.yaml`, a schema of its own, and an export that refuses to read it (`export/held.py`; how it works is in the README under "Data that is held"). `permission: true` for Elections Ontario covers fetching only. None of these documents is sent to a language model, because that would pass them to others |

### Figures

| Decision | Detail |
|---|---|
| Personnel spending per full-time equivalent | Every year is shown; extreme years are named and explained in a note, not hidden |
| Who was paid | Every year from 2002-03, ten payees per program and year; 9 MB of lazily loaded files accepted |
| CanadaBuys overlap | Printed as a range from strict to loose matching, worked out at each export |
| "Worth a closer look" summary | Names the top items of each signal, each under its rule and ordinary reason |
| Possible duplicates (2026-12-25) | Detected, marked and listed, never removed. The rule: same organization, name, day and amount of $1 million or more under another reference (`export/queries/setup_possible_duplicates.sql`, threshold in `export/config.py`). A contract is compared by its value at award, because two reports of one contract often differ in the value now |
| Canadian Grain Commission (2026-12-25) | Stays in the "approved money not spent" signal. The signal now says in which vote or fund each organization left money, and what a revolving fund is |
| Names that name nobody (2026-12-25) | "REDACTED", "NULL", "Individual" and the like are no names, for vendors, recipients and payees alike, by one list (`ingest/names.py`). Each is one of four kinds, kept beside the empty name and labelled apart: withheld by the publisher, not filled in, a kind of supplier or recipient, or one entry for many recipients. Leaving out private people's names is said to be normal practice, not a gap |
| Batch reports (2026-12-25) | Entries that stand for many recipients are taken out of the ranking of recipients and shown beside it in a chart and a table of their own, by year, department and program. They stay in every total. For the same reason no amount without a name is a bar in any ranking of names: it is listed beside the bars with its label |
| Finance signals (2026-12-25) | Four, with these lines: a school board 5% or more above its plan in 3 or more of the newest 6 years; a Crown corporation with a net loss above $10 million in 3 or more of the newest 5, counted after money from the government; debts written off, forgiven or waived at least twice an organization's usual year (the middle one of its other years) and $50 million or more; interest taking a larger share of a government's revenue 3 years in a row |
| Programs of federal grants (2026-12-25) | Read from the description where the department left the program blank. A description counts only if it is a name the same department writes in its program field elsewhere, or if the entry is a batch report and the text is short enough to be a name (`_read_programs` in `ingest/federal.py`). A program that a text only mentions is not taken, and near-duplicates are not merged. `core.grants.program_from` marks each one read this way, and the page says how many they are and what they are worth |
| Federal headline total (2026-12-25) | Stays the monthly one. The monthly and audited totals measure the same thing: the audited one is higher in every year checked, because costs are added when the year is closed. For closed years the audited spending total is shown beside the monthly one, with the steps between them. This replaces the question whether to switch to the audited figure |
| A government's result (2026-12-25) | Revenue minus spending and interest on debt are headline numbers of the finances page only, from the audited accounts. Where the unaudited monthly accounts are used, the name of the count says they are before year-end changes, and the gap to the final result is broken down beside the figure and, year by year, on the federal finances page |
| School boards in 2023-24 (2026-12-25) | The year counts towards the signal, although all 72 boards were over their plans. The reason, back pay for the years under Bill 124 that the Province funded, is printed with it (`PERIOD_NOTES` in `export/config.py`). What a board spent above plan beyond its extra revenue is shown as a second reading; the rule is unchanged |
| Penalties under a member's name (2026-12-25) | Kept. The row itself says that a penalty is for a report or declaration not made in time |
| Well-known companies (2026-12-25) | Not hidden: Amazon, Rogers and the like are named where members' offices bought from them. The rule is in section 3.5 |
| Transit signals (2026-12-25) | Rest on the returns every Ontario municipality files, not on round numbers. Against its own past: the share of running costs paid by fares is more than 4.3 points below the service's average of 2015 to 2019. The margin is the 5th percentile of the 243 changes from one year to the next, 2009 to 2019, in the 25 services with a million trips or more. Against its peers: the cost of a trip beyond fares is in the highest quarter of those services in the year. No size bands: size mattered somewhat before 2020 (rank correlation -0.4 to -0.5) and hardly since 2022. Both results are shown for every service on the Transportation page. Confirmed the same day: the margin and the flag against its own past stay as built, although 17 of 22 services raise it |
| School boards over plan (2026-12-25) | The rule stays as built, with 17 boards. Counting only years in which more was spent above plan than was taken in above it was considered and not chosen |
| Lobbying of Toronto's council (2026-12-25) | Members are named with the number of contacts that lobbyists reported with them and their staff. The page says that lobbyists decide whom to contact |

### The site

| Decision | Detail |
|---|---|
| Name and identity | "Canada Public Money Tracker"; a maple leaf mark; the flags of Canada and Ontario; one preview image for shared links. It must not look like a government site, and says it is independent and non-commercial |
| Two pages for each government (2026-12-25) | What it spends, and its finances (revenue, debt, what is not collected, what it owns, staff), for all three alike. The rule is in `web/README.md` |
| Hosting | Render static site, built from `web/`, redeployed on each push to `main`. **2026-12-26**: the service is linked to `render.yaml` as a Blueprint that syncs by itself, so its settings and headers are changed in that file, on `main`, and not in the dashboard. The headers let pages on other sites read the data files |
| Open to contributions | Every page links to the repository; `CONTRIBUTING.md` for people, `AGENTS.md` for coding agents; issue and pull-request templates |
| Open to programs | `llms.txt`, `llms-full.txt`, `data/index.json`, `schema/`, `summaries/`, a sitemap. **2026-12-25**: `llms-full.txt` no longer repeats every summary. It holds each page's finding, main figures and list of sections, up to 120 KB, and does not grow with the length of any list. A summary longer than 40 KB is split into a file for each section. The guide is `docs/data-access.md` |

### PDF analysis

| Decision | Detail |
|---|---|
| Service | OpenRouter, with the prompts and formats kept in the repository |
| Figures | Every important figure from every document type, budgets included, so numbers can be recovered without paying to read again |
| Summaries | One per document and one per section |
| Council pay reports | Read: they name elected members, who hold public office |
| Budget | US$25 for all runs together. The default set is expected to cost more: see "Measured" above |
| Models | Not chosen yet: to be settled by published benchmarks and the project's own comparison run on its documents |
