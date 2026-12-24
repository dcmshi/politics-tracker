# Politics Tracker — Design Doc

Status: draft, data-source survey complete. Nothing downloaded or built yet.
Sources last checked: 2026-12-23.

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
- **Licences differ.** Most data is under an Open Government Licence; Ontario Public Accounts files are under the Ontario.ca Terms of Use instead.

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
| Public Accounts of Canada | Audited final spending | Annual | HTML | API (entry exists) |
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

### 3.2 Ontario

| Source | What it gives | Granularity | Format | Verified |
|---|---|---|---|---|
| Public Accounts: Detailed Schedule of Payments | Ministry payments to vendors and transfer recipients, 2014-15 to 2025-26 | Annual | CSV | API |
| Public Accounts: Ministry Statements and Schedules | Spending, revenue, assets by ministry and program (84 files) | Annual | CSV | API |
| FAO Expenditure Monitor | Unaudited spending vs. plan by ministry and program | Quarterly | PDF; spreadsheet download unconfirmed | Page; Hand for spreadsheet |
| Ontario Builds: key infrastructure projects | Projects by category | Quarterly updates | CSV | API |
| Public sector salary disclosure ("Sunshine List") | Everyone paid $100K+ | Annual, 1996–2020 on data.ontario.ca; 2021–2025 on ontario.ca | CSV (to 2020) | API to 2020; Hand for 2021–2025 |
| Financial Information Return (FIR) | Every municipality's finances, including Toronto | Annual | data.ontario.ca copy stops at 2020; FIR site has open data by schedule and year | Page |
| Legislative Assembly (ola.org) data resources | MPP expenses, some CSV/JSON | — | — | Hand (site blocks scripted requests) |
| ola.org bills and votes | Bills since 1995; recorded votes from the 43rd Parliament | Per bill/vote | HTML | Hand |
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
| Toronto Auditor General reports | Audit findings | Per report | HTML/PDF | Page |

### 3.4 Cross-level

| Source | What it gives | Granularity | Verified |
|---|---|---|---|
| StatCan 10-10-0005 | Spending by function, consolidated governments, 2008–2025 | Annual | API |
| StatCan 10-10-0024 | Spending by function, by government component | Annual | API |
| StatCan 10-10-0017 | Provincial/territorial government finance | Annual | API |
| StatCan 10-10-0020 | Municipal and local government finance | Annual | API |
| CIHI National Health Expenditure tables | Provincial health spending by use of funds, 1975 onward | Annual, XLSX | Page |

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

**Recommendation: flat files plus one pull script, run monthly. No Scrapy.**

Why: almost every source is a direct CSV/XLSX download or a JSON API (three CKAN portals and StatCan). Scrapy is built for crawling many HTML pages, and very little here needs that.

- **Pull script** (Python): a source list (name, URL or dataset id, format, refresh cadence) and one downloader that saves each file to `data/raw/<source>/<pull-date>/`. Raw files are kept unchanged so every number can be traced back.
- **Skip unchanged files**: CKAN reports a last-modified date per file; only re-download when it changes.
- **Load step**: clean each raw file into a tidy table and load it into a single local DuckDB (or SQLite) file for querying and charts. Federal contracts and grants are over 1.3M rows each, which is fine for DuckDB.
- **Schedule**: monthly via Windows Task Scheduler is enough. The fastest sources that matter are monthly; daily ones (Toronto bids, CanadaBuys) lose nothing by being pulled monthly since they are cumulative.
- **Exceptions that need more than a download**:
  - House of Commons expense pages: fetch the page per quarter, then follow its CSV link. A few lines of `requests` + HTML parsing.
  - PDF-only sources (Toronto variance reports, Toronto remuneration report, FAO, auditor reports): table extraction with a PDF library, plus manual review. This is parsing work, not crawling.
  - ola.org: blocks scripted requests, so it would need a real browser (Playwright) or manual downloads. Decide after the manual check in section 7.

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
