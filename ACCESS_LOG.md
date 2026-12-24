# Access log

Sources we want but could not fully fetch, and why. Add a row whenever a spider or script is refused, blocked or finds nothing; remove it when the source is fully pulled.

Status values: **blocked** (site refuses us), **partial** (some files missing), **not built** (no spider yet), **workaround** (fetched another way; say how).

Data-quality questions (things we fetched but do not yet trust) are listed at the bottom.

| Source | Level | Status | What happened | Checked | Next step |
|---|---|---|---|---|---|
| Legislative Assembly of Ontario (ola.org): bills and votes before 2022 | Ontario | partial | The site no longer refuses scripted requests (retested 2026-12-23 with normal settings, HTTP 200), so MPP expenses, bills and recorded votes are now pulled by the `reports` spider. Only the 43rd and 44th Parliaments (August 2022 onward) are pulled for bills and votes. | 2026-12-23 | Widen the `ola_bills` and `ola_votes` entries in `sources.yaml` if earlier years are wanted |
| MPP salary amounts | Ontario | partial | No pay table is published as data. The Legislative Assembly Act is saved as a web page: section 61 sets the base salary at 75% of an MP's sessional allowance, which is in the `mp_salaries` file. | 2026-12-23 | Compute base pay from that rule; take extra pay for office-holders from sections 62 onward |
| Toronto council meeting system (secure.toronto.ca/council, TMMIS): agenda items | Toronto | blocked | Every scripted request returns HTTP 403, including robots.txt. The older address, app.toronto.ca, does not connect. The PDFs themselves are on www.toronto.ca, which allows us. | 2026-12-23 | Owner to decide: browse the agenda items by hand, or ask the City Clerk for an export |
| Toronto operating and capital variance reports | Toronto | partial | With the meeting system blocked, nothing lists these PDFs, so 53 files were found by web search (2007 year-end, then September 2012 to September 2026). Main reports not found include operating for year-end 2016, 2024 and 2025 and April 2025; capital for year-end 2015-2018, 2020, 2021 and 2023, and for September 2025 and all of 2026. Appendices are mostly missing. | 2026-12-23 | Add addresses to `toronto_variance_reports` in `sources.yaml` as they are found |
| Finance Canada Fiscal Monitor back issues (publications.gc.ca) | Federal | blocked | 186 of 321 listed PDFs saved (September 2007 to September 2026, with a gap from mid-2011 to mid-2013), then the host's firewall sent a script challenge in place of one PDF and answered robots.txt with a "Web Page Blocked" page. We stopped and did not retry the files. The canada.ca page only links to this host. | 2026-12-23 | Owner to decide: wait and resume at a much slower rate, or do without 1996-2007. StatCan table 10-10-0133 covers 2009 onward |
| Auditor General of Canada reports before the site moved to canada.ca | Federal | partial | The old site (oag-bvg.gc.ca) now answers "couldn't find that Web page" for report pages and the old index. Only the reports listed on canada.ca are pulled. | 2026-12-23 | Look for older reports at Library and Archives Canada |
| Public Accounts of Canada before 2023 | Federal | partial | 2023 to 2026 are pulled (all three volumes, PDF). Earlier years are only at Library and Archives Canada, behind a page that asks the reader to accept its terms; not clicked through. | 2026-12-23 | Owner to read and accept the terms, or download by hand |
| Senate expense line items before 2024 | Federal | partial | Quarterly summary and contract tables and line items are pulled from 2024. Line items need about 150 requests a quarter, so only the latest three years were run. | 2026-12-23 | Run `senate_expenses -a details=1` without `since` (about 4,500 requests) if wanted |
| Ontario Expenditure Estimates and quarterly finances as data files | Ontario | partial | Published only as web pages; no CSV or XLSX on ontario.ca or in the data.ontario.ca search. The pages are saved as HTML. | 2026-12-23 | Read the tables from the saved pages |
| Toronto open data: operating budget, capital budget by ward, consulting services, councillor office expenses (XLSX/XLS/ZIP files) | Toronto | workaround | robots.txt disallows `/dataset/*/resource/*/download/*`, so the spider skips these files. Fetched with a real browser instead (`tracker_scrapers/browser_fetch.py`) on the owner's instruction. | 2026-12-23 | Confirm all listed files saved |
| Infrastructure Canada project list (infrastructure.gc.ca host) | Federal | blocked | Host drops the connection, including for robots.txt. | 2026-12-23 | Retry; look for the file on another host |
| House of Commons per-MP detailed travel, hospitality and contract reports | Federal | partial | Spider supports it (`-a details=1`) but it is about 1,000 requests per quarter and has only been run for a test quarter. | 2026-12-23 | Run for all quarters when wanted |
| Federal contracts: "Aggregated total, $10K and under" and "legacy data" files | Federal | partial | Only the main `contracts.csv` is on disk and the later logs show no attempt at the other two. The spider may be filtering them out. | 2026-12-23 | Check the spider's file filter for this dataset |
| CanadaBuys award notices and contract history | Federal | blocked | The files are hosted on `canadabuys.canada.ca`, whose robots.txt disallows them. They overlap the proactive-disclosure contracts already loaded. | 2026-12-23 | Owner to decide whether to fetch with a browser; low priority |
| Ontario open data: Public Accounts payments, ministry statements, municipal returns, Sunshine List 1996-2020 | Ontario | partial | The portal's robots.txt disallows its API, so files are found by reading one web page per file at 10 s each (about 250 pages). Pull still in progress. | 2026-12-23 | Confirm every dataset complete when the crawl ends |
| openparliament.ca API | Federal | not built | The site asks automated clients to put a contact email in the user agent; we do not send personal details. Official Parliament sources are used instead. | 2026-12-23 | Owner to decide whether to supply a contact address |

## Data-quality questions to investigate

Fetched and loaded, but with an open question. Each is kept as published until checked.

| Source | Question | Why it matters |
|---|---|---|
| Federal contracts | The procurement code "AC" (advance contract award notice) is counted as non-competitive, based on the rows themselves: 9,178 of 11,434 cite a limited-tendering reason and none reports more than one bid. No data dictionary was on disk to confirm, and Treasury Board policy may treat these as competitive. | Moves 6,360 contracts worth $12.9B between categories. Check the published data dictionary. |
| Federal contracts | Procurement method is unknown for 40-50% of contracts in most years 2010-2016 and nearly all before 2008. | Sole-source share cannot be trended before 2017. |
| Federal grants | Coverage before about 2018 looks incomplete (total jumps from $26.5B in 2017 to $80.4B in 2018). | The jump is probably a reporting change, not spending. |
| Federal grants | Some likely duplicates remain (about $1.2B across the 15 largest departments, identical on every loaded field under different ids). | Slight overstatement of totals. |
| Toronto awarded contracts | Three amounts may be missing a decimal point: Furfari Paving 2016 ($600,634,255), Pave-Tar 2019 ($270,287,697), Rabcon 2019 ($293,099,000). | Would distort any "largest contracts" view. Kept out of rankings until checked. |
| Toronto council votes | 75% of votes have no date, including nearly all City Council votes before November 2022. | Votes can only be grouped by council term or agenda year. |
| Site election markers | Election and change-of-government dates in the site were entered from memory. | Being verified against official sources before they appear on charts. |
| Toronto operating budget 2022-2026 | The published files no longer list most of Toronto Water's reserve contributions, so totals are short by about $1.0-1.2B a year. | The 2021 to 2022 change looks flat when it is not. |
| Toronto capital plan 2014 | The file holds $0.58B against $2.3-5.3B in other years, so it is clearly partial. Kept out of the standard tables. | 2014 capital is missing from charts. |
| Toronto capital plan by ward | About 80-90% of capital dollars are labelled "City Wide". | A ward map shows only a small share of capital spending. |
| Toronto consulting spending 2016 | The sheet prints a $11.1M total but its rows add to $31.9M. Rows were kept. | One of the two is wrong at the source. |
| Toronto community grants 2019 | Angel Foundation ($10.9M) and Toronto Foundation for Student Success ($4.0M) look swapped compared with every other year. Left as published. | Likely publisher error. |
| Toronto councillor office expenses 2013 | No file on the portal carries councillor names or wards for 2013. | Per-councillor figures exist for 2008-2012 and 2014 to March 2016 only. |
| Federal spending: GC InfoBase vs Fiscal Monitor | The two annual totals differ by $21B to $174B a year (InfoBase lower). Believed to be cash-basis appropriations versus accrual accounting plus Employment Insurance and tax-system benefits, but that explanation is not stated in the files. | The two must never be added or compared as if equal; confirm the reconciliation against the Public Accounts. |
