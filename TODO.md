# TODO

See `DESIGN.md` for sources, verification status and pipeline rationale.

## Manual checks (you, in a browser)

- [ ] **ola.org data resources** — what is offered for MPP expenses, votes and bills, and in what format (CSV/JSON/API). The site refuses scripted requests.
  - https://www.ola.org/en/office-assembly/library-research/data-resources
  - https://www.ola.org/en/office-assembly/whats-happening/votes-search-tool-now-available
  - https://www.ola.org/en/legislative-business/bills/parliament-44/session-1
- [ ] **MPP salaries** — find the official current pay table. News reports give $157,350 base from 2025 (75% of MP pay); the legal basis is Bill 34.
  - https://www.ola.org/en/legislative-business/bills/parliament-44/session-1/bill-34
  - https://www.ontario.ca/laws/statute/s25002
- [ ] **Sunshine List 2021–2025** — each year's page has a "Download data / CSV" button whose link is built by script. Click it and note the file URL pattern.
  - https://www.ontario.ca/public-sector-salary-disclosure/2025/all-sectors-and-seconded-employees/
  - https://www.ontario.ca/public-sector-salary-disclosure/2024/all-sectors-and-seconded-employees/
  - https://www.ontario.ca/page/public-sector-salary-disclosure (index of all years)
- [x] **House of Commons "Salaries" column** — resolved: the page states it is the salaries of Members' *employees*, not the MP's own pay. MP pay must come from the rate table.
  - https://www.ourcommons.ca/proactivedisclosure/en/members/2026/1
  - https://www.ourcommons.ca/proactivedisclosure/en/members/understandingreport
- [ ] **MP pay rate table** — confirm this page lists sessional allowance and additional salaries by year (page loads; contents not inspected).
  - https://lop.parl.ca/sites/ParlInfo/default/en_CA/People/Salaries
- [x] **FAO Expenditure Monitor spreadsheet** — resolved: an XLSX of unaudited spending by ministry and program is published with each report.
  - https://fao-on.org/en/report/2025-26-expenditure-monitor-q2/
  - https://fao-on.org/wp-content/uploads/report/2025-26-expenditure-monitor-q2/2025-26-Q2-Unaudited-Spending-by-Ministry-and-Program-EN.xlsx

### Lower priority

- [ ] Fiscal Monitor page on canada.ca (failed to load from this machine): https://www.canada.ca/en/department-finance/services/publications.html
- [ ] Federal infrastructure project list — is there something newer than the July 2025 file? https://housing-infrastructure.canada.ca/plan/icip-list-liste-pidc-eng.html
- [ ] CIHI health spending tables — direct download link: https://www.cihi.ca/en/national-health-expenditure-trends
- [ ] Senate expenses — any CSV export? https://sencanada.ca/en/proactive-disclosure/
- [ ] Toronto council remuneration report (PDF): https://www.toronto.ca/city-government/council/budgets-and-expense-reports

## Build

### Phase 0 — project setup
- [x] `git init`, `.gitignore` (exclude `data/`)
- [x] Python project (`uv`), dependencies: `requests`, `duckdb`, `polars`, `openpyxl`, `pyyaml`
- [ ] Folder layout: `sources.yaml`, `pull.py`, `load/`, `data/raw/<source>/<pull-date>/`, `data/tracker.duckdb`

### Phase 1 — pull script
- [ ] `sources.yaml`: name, level, kind (ckan / statcan / url / page-link), id or URL, cadence
- [ ] CKAN downloader (federal, Ontario, Toronto) with skip-if-unchanged on last-modified
- [ ] StatCan downloader (full-table CSV)
- [ ] Plain URL downloader (LEGISinfo JSON, Commons votes XML, FAO XLSX)
- [ ] Page-link downloader (House of Commons quarterly expense CSVs)
- [ ] Pull log (what was fetched, when, size, hash)

### Phase 2 — first data: federal monthly + Toronto
- [ ] Load StatCan 10-10-0133 (monthly federal finances)
- [ ] Load Toronto operating budget, capital by ward, voting record, councillor expenses, PCard, bids
- [ ] First charts: monthly federal timeline; Toronto budget by program

### Phase 3 — federal contracts and grants
- [ ] Load contracts over $10K (1.34M rows) and grants (1.38M rows)
- [ ] Flags: sole-source share, amendment growth, vendor concentration, year-end spikes

### Phase 4 — sector mapping
- [ ] Common sector list based on StatCan function categories
- [ ] Mapping tables: federal departments/programs, Ontario ministries/programs, Toronto programs
- [ ] Inflation and population series for real per-capita figures
- [ ] Rule for federal → provincial → municipal transfers to avoid double-counting

### Phase 5 — Ontario
- [ ] Public Accounts schedule of payments and ministry statements
- [ ] FAO quarterly XLSX
- [ ] Sunshine List (1996–2020 via portal; 2021–2025 pending manual check)
- [ ] Ontario Builds projects

### Phase 6 — politicians
- [ ] Pay rate tables (MP, MPP, council) as small hand-maintained files
- [ ] Expenses: Commons, federal travel/hospitality, Toronto councillors; MPP pending ola.org check
- [ ] Votes: Commons, Toronto council; Ontario pending ola.org check

### Phase 7 — PDF and report sources
- [ ] Toronto operating/capital variance reports
- [ ] Auditor general findings index (federal, Ontario, Toronto)

### Phase 8 — scheduling and output
- [ ] Monthly run via Windows Task Scheduler
- [ ] Dashboard (format to be decided)
