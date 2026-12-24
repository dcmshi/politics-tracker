# politics-tracker

Tracks public money for the **Government of Canada**, the **Government of Ontario** and the **City of Toronto**, using only published open data:

- where tax dollars go, by sector and over time
- what politicians are paid and what they expense
- signals worth a closer look (sole-source contracts, contracts that grow after award, unspent or overspent budgets, year-end spending spikes)

Signals are prompts for a closer look, not proof of waste.

## What is on the site

| Page | Answers |
|---|---|
| Overview | where each $100 goes, and the federal balance |
| Federal, Ontario, Toronto | one government's spending, budgets and accounts |
| Explore | from a whole government to a sector, organization, program, type of spending and single records, for any year, with who was in office; federal departments also with their staff and with who they paid, since 2002-03 |
| Sectors, Contracts and grants, Infrastructure | one subject across the governments |
| Worth a closer look | programs, organizations and contracts that match a fixed rule, with the threshold and the ordinary reason |
| Politicians | pay, expenses and voting |
| Votes on public money | budget, supply and tax votes, by party and by member |
| Grants by riding | federal grants by the recipient's riding, and who held it that day |
| About the data | every source, its date and its limits |

## How it works

```
spiders ──► data/raw/ ──► loaders ──► data/tracker.duckdb ──► export ──► web/static/data/*.json ──► static site
(Scrapy)   (source files)  (ingest/)   (standard tables)      (export/)                              (web/)
```

Every step is **incremental** and can be re-run at any time:

| Step | Skips work when |
|---|---|
| Download | the publisher has not changed the file (publisher's last-modified stamp, HTTP ETag, or a file marked as never changing) |
| Load | a loader's code and the raw folders it reads are unchanged |
| Export | a page's JSON content is unchanged |

Nothing downstream is hand-edited, so deleting `data/tracker.duckdb` or `web/static/data/` and re-running rebuilds them from the raw files.

## Setup

Requirements: [uv](https://docs.astral.sh/uv/) (Python 3.12+), Node.js 20+ for the site, about 15 GB of free disk for the raw files and the database.

```
git clone https://github.com/dcmshi/politics-tracker
cd politics-tracker
uv sync
uv run playwright install chromium     # only needed for the "browser" step below
cd web && npm install && cd ..
```

## Re-create everything

```
uv run python pipeline.py
```

That runs these steps in order. Each can be run alone, and several can be named together (`pipeline.py ingest export site`):

| Command | What it does | First run | Re-run |
|---|---|---|---|
| `uv run python pipeline.py pull` | Downloads every source with the Scrapy spiders into `data/raw/` | about 15 hours, half of it for MPs' expense line items; `--only` takes it in parts | under an hour: some sites ask for 10–20 s between requests |
| `uv run python pipeline.py browser` | Downloads files a site's robots.txt keeps from the spiders, using a real browser; only for datasets marked `browser: true` in `sources.yaml` | 2 minutes | seconds |
| `uv run python pipeline.py ingest` | Loads the raw files into the standard tables in `data/tracker.duckdb`, then takes the space left by replaced rows out of the file | 3–5 minutes | seconds |
| `uv run python pipeline.py export` | Writes the aggregates the site shows to `web/static/data/*.json` | about a minute | seconds |
| `uv run python pipeline.py inventory` | Refreshes `inventory/` (the list of every source file) | 1 minute | seconds |
| `uv run python pipeline.py site` | Builds the static site into `web/build/` | 1 minute | 1 minute |

Options: `--only a,b` limits `pull` to those spiders, `ingest` to those loaders and `export` to those pages. `--force` re-runs loaders whose inputs have not changed.

To view the site while working on it:

```
cd web
npm run dev
```

## Downloading the data (crawlers)

Spiders live in `tracker_scrapers/spiders/`. What each one pulls is listed in [`sources.yaml`](sources.yaml); add a dataset there rather than in code.

```
uv run scrapy list                                        # all spiders
uv run scrapy crawl toronto_open_data                     # one spider
uv run scrapy crawl canada_open_data -a only=contracts    # one dataset of one spider
uv run scrapy crawl ontario_open_data -a dry_run=1        # list what would be fetched, download nothing
```

| Spider | Source |
|---|---|
| `canada_open_data` | open.canada.ca: contracts, grants, GC InfoBase, Public Accounts tables (payments by recipient and supplier since 2002-03), travel and hospitality expenses, CanadaBuys (listed here, fetched by the browser step) |
| `ontario_open_data` | data.ontario.ca: Public Accounts, Ontario Builds, municipal returns, Sunshine List 1996–2020 |
| `ontario_sunshine` | ontario.ca: Sunshine List 2021 onward |
| `toronto_open_data` | open.toronto.ca: budgets, council votes, expenses, contracts, grants, planned capital projects, police spending, development charges |
| `statcan` | Statistics Canada tables: monthly federal finances, spending by function, CPI, population |
| `parliament` | Bills (LEGISinfo), House of Commons votes and how each MP voted |
| `commons_expenses` | MPs' quarterly expense summaries and line items |
| `senate_expenses` | Senators' expense disclosures and line items |
| `pbo` | Parliamentary Budget Officer publications |
| `reports` | Fiscal Monitor issues, Public Accounts, auditor and budget documents; Ontario Estimates and quarterly finances; Ontario bills, votes and members since 1995 |
| `page_links` | Sites that publish files as page links: FAO Expenditure Monitor, CIHI, municipal returns |

**A normal pull keeps everything current.** `pipeline.py pull` passes no arguments, so what a spider fetches is decided in `sources.yaml`:

| Setting | Effect |
|---|---|
| `ballots: true` (parliament) | how each member voted, one file per vote |
| `details: true` (commons_expenses, senate_expenses) | line items for each member |
| `since: 2024` (senate_expenses) | leave out earlier years; not set, so everything published is fetched |
| `immutable: true`, `period: <regex>` (a site under `reports`) | files are final once published, or once a newer period is listed |

An argument overrides the setting for one run, for example `-a ballots=0`. The first pull of these is long. After that a closed parliament, session or quarter is final and is not requested again, so a run costs only the open one.

New parliaments, sessions, quarters, budgets and Public Accounts are found from each publisher's own list. Two lists are kept by hand in `sources.yaml` because no page we may read gives them: Toronto's variance reports, and the past years of the printed Public Accounts of Canada (2023 to 2025, needed only for a new copy of the project).

How the spiders behave:

- They obey each site's `robots.txt` and requested delay, and identify themselves as a bot.
- Files are saved unchanged under `data/raw/<spider>/<source>/`. Files of 200 MB or more are streamed to disk.
- State for incremental runs is kept under `data/raw/_state/`; per-run logs under `data/raw/_logs/` and `data/raw/_pulls/`.
- If a site's firewall starts sending web pages in place of PDFs, nothing more is requested from it in that run.
- Files that robots.txt keeps from them are only listed, in `data/raw/_blocked/`. The `browser` step (`tracker_scrapers/browser_fetch.py`) fetches those whose dataset has `browser: true` in `sources.yaml`, and leaves the rest. It skips unchanged files the same way the spiders do.

The raw files are not committed (over 11 GB). Instead, [`inventory/files.csv`](inventory/files.csv) records every file's source URL, size, SHA-256 checksum and fetch time, and [`inventory/sources.csv`](inventory/sources.csv) summarises them per source, so a fresh pull can be compared against ours.

Sources we could not fetch, and open questions about data we did fetch, are in [`ACCESS_LOG.md`](ACCESS_LOG.md).

## Loading the database (ingestion)

```
uv run python -m ingest --list                 # every loader
uv run python -m ingest                        # run all (skips unchanged)
uv run python -m ingest --only toronto         # one level
uv run python -m ingest --only federal.contracts --force
uv run python -m ingest --compact              # only reclaim unused space (part of pipeline.py ingest)
```

- Loaders are in the modules of `ingest/`, by level or publisher; each reads one source and writes to the standard tables defined in [`ingest/schema.sql`](ingest/schema.sql).
- Schema `core` holds the standard tables; schema `raw` keeps wider as-published tables for detail.
- Amounts are Canadian dollars. Every row keeps the loader (`source`) and file it came from.
- Sectors are assigned from [`ingest/seeds/sector_map.csv`](ingest/seeds/sector_map.csv); edit that file and re-run to change the mapping. `uv run python -m ingest.sectors` lists the largest unmapped organizations.

| Table | One row is |
|---|---|
| `core.spending` | money planned or spent by a government body in a period (month, quarter or year) |
| `core.contracts` | one contract, at its latest value |
| `core.grants` | one grant or contribution agreement |
| `core.payments` | a payment to a named payee without contract detail |
| `core.staffing` | full-time equivalents of a program in a year, actual or planned |
| `core.public_salaries` | one person on a public-sector salary disclosure for a year |
| `core.expenses` | an expense claimed by or for a named person or office |
| `core.bills`, `core.votes`, `core.vote_ballots` | a bill; a recorded vote; one member's vote |
| `core.infrastructure_projects` | one infrastructure project |
| `core.reference_series` | consumer price index and population, for real per-capita figures |

Query it directly with the DuckDB CLI or Python:

```
uv run python -c "import duckdb; print(duckdb.connect('data/tracker.duckdb', read_only=True).sql('select level, count(*) from core.contracts group by 1'))"
```

Rules that keep the numbers honest (see [`DESIGN.md`](DESIGN.md)):

- In `core.spending`, use one `source`, one `measure` and one `grain` per query. Different sources describe the same money at different breakdowns and must not be added together.
- Every way of counting a government's spending is defined once, in `export/sources.py`, and set side by side on the About page.
- CanadaBuys contracts stay in schema `raw`: departments report many of the same contracts themselves, and nothing tells dependably which. The Contracts page shows them in a section of their own, on their own basis, and they are never added to the disclosed contracts.
- Contract and grant values are multi-year commitments, not annual spending.
- Federal and Ontario figures cannot be summed: transfers between governments are counted by both.

## Exporting the aggregates

```
uv run python -m export                      # every page
uv run python -m export --only contracts     # one page
```

Each page of the site reads one JSON file from `web/static/data/`; what is too long for a page is in a folder of the same name. The queries behind each file are in `export/`, and the shape of every file is defined in `web/src/lib/data/types.ts`. These JSON files are committed, so the site can be built without the database.

Every run also writes what programs read, from those files and the list of pages in `export/site.py`:

| File on the site | Holds |
|---|---|
| `/llms.txt`, `/llms-full.txt` | the site in brief with links to everything below; all summaries in one file |
| `/data/index.json` | the catalogue: every data file with its contents, governments, sources, licences, ways of counting, dates, size and schema |
| `/summaries/<page>.md` | each page in Markdown, with the basis, period and source of every figure |
| `/schema/*.schema.json` | the JSON Schema of every data file, written by `npm run validate-data -- --schema` |
| `/sitemap.xml`, `/robots.txt` | the pages and summaries, for crawlers |

## Development

`uv sync` also installs the development tools. Before pushing:

```
uv run pytest                  # tests: a few seconds, no downloaded data or network needed
uv run ruff check --fix        # lint
uv run ruff format             # format
uv run ty check                # type check
cd web && npm run check && npm run validate-data && npm run build
```

Tests are in `tests/`, with small made-up input files in `tests/fixtures/`. The tools are configured in `pyproject.toml`.

GitHub Actions ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) runs the same checks on every push and pull request, but never downloads source data. The browser test of the site (`npm run smoke`, see [`web/README.md`](web/README.md)) is not part of it; run that locally after changing pages.

## Contributing

Corrections and new sources are welcome as issues and pull requests. [`CONTRIBUTING.md`](CONTRIBUTING.md) covers the checks and the rules for handling figures. [`AGENTS.md`](AGENTS.md) has the layout, commands and step-by-step recipes, for coding agents and people.

## Project files

| Path | Contents |
|---|---|
| `DESIGN.md` | goals, constraints, source survey, planned outputs |
| `ACCESS_LOG.md` | blocked or partial sources; data-quality questions |
| `VIZ_SPEC.md` | which chart answers which question, page fixes, and the rules the site follows |
| `TODO.md` | manual checks and build phases |
| `CONTRIBUTING.md` | how to report a wrong figure, and how to add to the project |
| `AGENTS.md` | layout, commands, rules and recipes for coding agents |
| `render.yaml` | how the site is hosted on Render |
| `sources.yaml` | every dataset the spiders pull |
| `tracker_scrapers/` | Scrapy project |
| `ingest/` | loaders, schema, sector mapping |
| `export/` | queries that produce the site's JSON, and the files for programs |
| `web/` | static site (SvelteKit, ECharts, MapLibre) |
| `inventory/` | list of every source file with URL and checksum |
| `pipeline.py` | runs the steps above |

## Licences of the data

Most sources are published under the Open Government Licence of Canada, Ontario or Toronto. Ontario's Public Accounts files are under the Ontario.ca terms of use instead. This project republishes aggregates with attribution and links to each source.
