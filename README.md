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
| Politicians | pay, expenses down to single purchases, declared gifts and trips, and voting |
| Money in politics | contributions to federal parties and candidates, and what the public pays towards them; no donor is named |
| Votes on public money | budget, supply and tax votes, by party and by member |
| Grants by riding | federal grants by the recipient's riding, and who held it that day |
| About the data | every source, its date and its limits |

## Use the data

Every page is also published as JSON and as Markdown, with a catalogue, schemas and an index for language models. [`docs/data-access.md`](docs/data-access.md) says which file to open, with examples in curl and Python, licences and how to cite. The other documents are listed in [`docs/README.md`](docs/README.md).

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

Requirements:

- [uv](https://docs.astral.sh/uv/), which installs Python 3.12 or later for you
- Node.js 20 or later for the site (CI and the deployed site use 24)
- git
- about 15 GB of free disk, only if you download the raw files and build the database

```
git clone https://github.com/dcmshi/politics-tracker
cd politics-tracker
uv sync                                # Python environment, from uv.lock
cd web && npm install && cd ..         # the site's packages
```

**To see the site, nothing else is needed.** The aggregates it shows are committed in `web/static/data/`, so it runs without downloading anything:

```
cd web
npm run dev                            # http://localhost:5173
```

**To check your setup:**

```
uv run pytest -q                       # the tests use small data of their own
cd web && npm run check && npm run validate-data && npm run build
```

**To rebuild the data yourself**, two optional pieces:

| Needed for | Set up with |
|---|---|
| The `browser` step: files a site's robots.txt keeps from the spiders, for datasets marked `browser: true` in `sources.yaml` | `uv run playwright install chromium` |
| The `analyze` step's paid part: reading PDFs with a model ([below](#reading-the-pdfs)) | `cp .env.example .env`, then put your [OpenRouter](https://openrouter.ai) key in `.env` as `OPENROUTER_API_KEY`. The file is ignored by git. Nothing is spent until you also give a run a budget |

Then follow [Re-create everything](#re-create-everything). Each step skips what has not changed, so a stopped run can be started again.

**Deployment.** The site is a static build (`web/build/`). It is hosted on [Render](https://render.com) as a static site: root directory `web`, build command `npm ci && npm run build`, publish directory `build`, `NODE_VERSION` 24. It redeploys on every push to `main` that changes `web/`. [`render.yaml`](render.yaml) holds these settings and the `Access-Control-Allow-Origin` headers for the data files. The service is linked to it as a Blueprint, so **a change to that file on `main` changes the live service**.

## Re-create everything

```
uv run python pipeline.py
```

That runs these steps in order. Each can be run alone, and several can be named together (`pipeline.py ingest export site`):

| Command | What it does | First run | Re-run |
|---|---|---|---|
| `uv run python pipeline.py pull` | Downloads every source with the Scrapy spiders into `data/raw/` | about 33 hours, nearly all of it for Ontario's lobbyists registry and MPs' expense line items; `--only` takes it in parts | under an hour: some sites ask for 10–20 s between requests |
| `uv run python pipeline.py browser` | Downloads files a site's robots.txt keeps from the spiders, using a real browser; only for datasets marked `browser: true` in `sources.yaml` | 5 minutes | seconds |
| `uv run python pipeline.py by_hand` | Says which files [a person has to save](#files-saved-by-hand), from where and to where, and records those that are there. Asks no site for anything | seconds | seconds |
| `uv run python pipeline.py analyze` | Reads the saved PDFs: their text on this machine, and figures and findings with a model on OpenRouter once a budget is set ([below](#reading-the-pdfs)) | 8 minutes for the text | seconds |
| `uv run python pipeline.py ingest` | Loads the raw files into the standard tables in `data/tracker.duckdb`, then takes the space left by replaced rows out of the file | 3–5 minutes | seconds |
| `uv run python pipeline.py export` | Writes the aggregates the site shows to `web/static/data/*.json` | about a minute | seconds |
| `uv run python pipeline.py inventory` | Refreshes `inventory/` (the list of every source file) | 1 minute | seconds |
| `uv run python pipeline.py site` | Builds the static site into `web/build/` | 1 minute | 1 minute |

Options: `--only a,b` limits `pull` to those spiders, `analyze` to those document families, `ingest` to those loaders and `export` to those pages. `--force` re-runs loaders whose inputs have not changed.

To view the site while working on it:

```
cd web
npm run dev
```

## Downloading the data (crawlers)

Spiders live in `tracker_scrapers/spiders/`. What each one pulls is listed in [`sources.yaml`](sources.yaml); add a dataset there rather than in code. Which official APIs exist, and why each is used or not, is in [`apis.yaml`](apis.yaml).

```
uv run scrapy list                                        # all spiders
uv run scrapy crawl toronto_open_data                     # one spider
uv run scrapy crawl canada_open_data -a only=contracts    # one dataset of one spider
uv run scrapy crawl ontario_open_data -a dry_run=1        # list what would be fetched, download nothing
```

| Spider | Source |
|---|---|
| `canada_open_data` | open.canada.ca: contracts, grants, GC InfoBase, Main Estimates, Public Accounts tables (payments by recipient and supplier since 2002-03, Crown corporations, debts written off, losses, taxes owed), travel and hospitality expenses; CanadaBuys and the federal fund for cities (listed here, fetched by the browser step) |
| `ontario_open_data` | data.ontario.ca: Public Accounts, Ontario Builds, highway programs, ambulance response times, municipal returns, Sunshine List 1996–2020 |
| `ontario_sunshine` | ontario.ca: Sunshine List 2021 onward |
| `toronto_open_data` | open.toronto.ca: budgets, council votes, expenses, contracts, grants, planned capital projects, police spending, development charges, developers' section 37 contributions; lobbyist registry, 2018 campaign contributions, ambulances and TTC ridership (listed here, fetched by the browser step) |
| `statcan` | Statistics Canada tables: monthly federal finances and debt, government accounts at every level, universities and school boards, hospitals and care homes, liquor and cannabis, spending by function, CPI, population (also by age), transit trips and fares |
| `parliament` | Bills (LEGISinfo) with their sponsors, House of Commons votes and how each MP voted |
| `bank_of_canada` | Interest rates by month: the policy rate, treasury bills, long federal bonds |
| `commons_expenses` | MPs' quarterly expense summaries and line items |
| `senate_expenses` | Senators' expense disclosures and line items |
| `pbo` | Parliamentary Budget Officer publications |
| `reports` | Fiscal Monitor issues, Public Accounts, auditor and budget documents; Ontario Estimates and quarterly finances; Ontario bills, votes and members since 1995; TTC budget notes and airport screening reports; two pages on federal funds for cities (fetched by the browser step) |
| `page_links` | Sites that publish files as page links: FAO Expenditure Monitor, Finance Canada's Fiscal Reference Tables, CIHI, municipal returns, Elections Canada's contributions |
| `ethics_registry` | Federal ethics commissioner: gifts, sponsored travel, recusals, orders and penalties |
| `ontario_expenses` | Travel, meal and hospitality claims of Ontario ministers, their staff and senior public servants |
| `ontario_lobbyists` | Ontario's lobbyists registry, read through its search form. The first full reading takes about 16 hours of running time and can be stopped and continued; later ones about an hour |
| `elections_ontario` | Contributions in Ontario. [Held](#data-that-is-held): fetched only when named, and never published until Elections Ontario consents |

**A normal pull keeps everything current.** `pipeline.py pull` passes no arguments, so what a spider fetches is decided in `sources.yaml`:

| Setting | Effect |
|---|---|
| `ballots: true` (parliament) | how each member voted, one file per vote |
| `bill_details: true` (parliament) | the sponsor of each bill, one file per bill |
| `details: true` (commons_expenses, senate_expenses) | line items for each member |
| `min_days: 7` (a dataset of an open data portal) | fetch it again at most every seven days, however often it changes; set for the federal contracts and grants, 3 GB that are put out again daily |
| `since: 2024` (senate_expenses) | leave out earlier years; not set, so everything published is fetched |
| `immutable: true`, `period: <regex>` (a site under `reports`) | files are final once published, or once a newer period is listed |

An argument overrides the setting for one run, for example `-a ballots=0`. The first pull of these is long. After that a closed parliament, session or quarter is final and is not requested again, so a run costs only the open one.

New parliaments, sessions, quarters, budgets and Public Accounts are found from each publisher's own list. Two lists are kept by hand in `sources.yaml` because no page we may read gives them: Toronto's variance reports, and the past years of the printed Public Accounts of Canada (2023 to 2025, needed only for a new copy of the project).

How the spiders behave:

- They obey each site's `robots.txt` and requested delay, and identify themselves as a bot.
- Files are saved unchanged under `data/raw/<spider>/<source>/`. Files of 200 MB or more are streamed to disk.
- State for incremental runs is kept under `data/raw/_state/`; per-run logs under `data/raw/_logs/` and `data/raw/_pulls/`.
- If a site's firewall starts sending web pages in place of PDFs, nothing more is requested from it in that run.
- What is marked `held: true` is left out of a normal pull: see [below](#data-that-is-held).
- Files that robots.txt keeps from them are only listed, in `data/raw/_blocked/`. The `browser` step (`tracker_scrapers/browser_fetch.py`) fetches those whose dataset has `browser: true` in `sources.yaml`, and leaves the rest. It skips unchanged files the same way the spiders do.
- Files that no program may have are [saved by hand](#files-saved-by-hand).

The raw files are not committed (over 11 GB). Instead, [`inventory/files.csv`](inventory/files.csv) records every file's source URL, size, SHA-256 checksum and fetch time, and [`inventory/sources.csv`](inventory/sources.csv) summarises them per source, so a fresh pull can be compared against ours. Files that are held are listed apart, in `inventory/held.csv`.

Sources we could not fetch, and open questions about data we did fetch, are in [`ACCESS_LOG.md`](ACCESS_LOG.md).

### Files saved by hand

Some sites let no program have their files: they answer the browser step, too, with a check for robots, which we do not try to get around. When the maintainer decides to save such a dataset by hand, it carries `by_hand: true` in `sources.yaml` (with `robots_blocked: true`, so the spider lists its files and asks for none). So far that is the federal lobbying registry.

1. `uv run python pipeline.py by_hand` prints each file's address and the full path to save it under.
2. Save the files in an ordinary browser under exactly those names, over any older copy. A browser that finds the name taken writes `name (1).zip`, which the next step reports.
3. Run `uv run python pipeline.py by_hand` again. It refuses a web page saved in place of a file, and records address, size, SHA-256 checksum and day, as for a download.
4. Run `ingest`, `export` and `inventory` as usual. The addresses change now and then; a pull of the spider that lists them brings the new ones.

### Data that is held

Four publishers (Elections Ontario, Metrolinx, the TTC and Ontario Health) ask in their terms for written consent before their data is reused. Their datasets carry `held: true` in `sources.yaml`. Held data is for the maintainer's own analysis, and the code keeps it off the site:

| Step | What `held: true` does |
|---|---|
| pull | the dataset is fetched only when it is named: `uv run scrapy crawl reports -a only=ttc_board` |
| analyze | none of its documents goes to a model, named or not; their text can be read on this machine (`python -m analysis text --only ttc_board`) |
| ingest | it is loaded into the schema `held`, in place of `raw` and `core` |
| export | stops with an error if anything it writes would read that schema or cite such a source (`export/held.py`) |
| inventory | its files are listed in `inventory/held.csv` |

The About page names what is held, without a figure. **To publish it**, add the publisher's written consent to [`consents.yaml`](consents.yaml), write `held: false` on the dataset, and run `ingest` and `export`: the data moves to the published tables. Either step alone changes nothing.

## Reading the PDFs

Some 3,400 saved PDFs (audits, budgets, variance reports) hold findings and figures that no data file has. The `analysis` package reads them, and Ontario's bills, in two stages:

1. **Text**, on this machine and free. Nearly every page has a text layer.
2. **Records**, with a language model through [OpenRouter](https://openrouter.ai), which costs money: every important figure and finding, each with its page and a quote, and a summary of the document and of each section. A record is kept only if its quote is on the page and holds the number. Pages without text are first read from their image.

**Nothing is sent or spent until you set a budget.** Take these steps in order; `run` refuses until `eval` has been done once (or with `--skip-eval`):

```
uv run python -m analysis --dry-run                             # files, pages, tokens and cost
cp .env.example .env                                            # then put your key in .env
uv run python -m analysis eval --dry-run                        # what comparing the candidate models costs
uv run python -m analysis eval --budget 5                       # compare them on the same pages
# choose the models under "jobs" in analysis/config.yaml
uv run python -m analysis ocr --budget 2                        # read the scanned pages with two models, and compare
uv run python -m analysis --only toronto_variance_reports --limit 5 --budget 2
```

| Option | Effect |
|---|---|
| `--only a,b` | families from `analysis/documents.yaml`, or file names (`ar2024.pdf`) |
| `--limit 5` | at most five documents per family, newest first |
| `--budget 2` | the most this run may spend, in US dollars |
| `--model escalate=<model>` | another model for one job in this run; `<model>@high` sets its effort |
| `--retry-failed` | ask again for the parts whose answers failed the checks |
| `--force` | do finished documents again, at full cost |

- **Cost control**: before each request the most it can cost is set aside, and the run stops when that does not fit. `total_usd` in `analysis/config.yaml` caps all runs together (US$25, less than the whole default set is expected to cost); `data/extracted/spend.jsonl` lists every charge. Set a limit on the key itself as well, on OpenRouter's site.
- **Models, prices and limits** are in [`analysis/config.yaml`](analysis/config.yaml). `uv run python -m analysis prices` compares the prices with OpenRouter's current list, and warns of a ceiling that no provider meets or that only a promotion meets. A model on promotion has both prices there, and the estimate shows both. Providers that keep prompts are allowed (`data_collection`), as the documents are public. The models to compare are listed there too, under `eval`.
- **Prompts and formats** are in `analysis/prompts/` and `analysis/schemas/`. The formats are v2: what the owner confirmed on 2026-12-24, with fields added since (`DESIGN.md`). Changing either makes its documents be read, and paid for, again.
- **Scanned pages** are read by two models from different makers, and numbers on which they differ are marked `in_doubt`. Twelve real scans with their numbers typed in are in [`analysis/scans.yaml`](analysis/scans.yaml), to test the models on.
- A page that several files of a family hold, such as a chapter and the whole annual report, is read once.
- **Re-runs** skip a document until its file, prompt, format or models change. What was paid for before a stop is kept.
- Results are in `data/extracted/documents/`; those that failed the checks are in `data/extracted/review/` and are not loaded. `ingest` puts the rest in `core.document_reads`, `core.document_sections`, `core.document_findings`, `core.document_figures` and `core.document_projects`.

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
- What was read from thousands of small pages and files (votes, bills, expense line items) is kept in `data/cache/parsed/`, so a loader that runs again opens only the files that are new or changed ([`ingest/parsed.py`](ingest/parsed.py)). The folder can be deleted: the next run makes it again.
- Amounts are Canadian dollars. Every row keeps the loader (`source`) and file it came from.
- Sectors are assigned from [`ingest/seeds/sector_map.csv`](ingest/seeds/sector_map.csv); edit that file and re-run to change the mapping. `uv run python -m ingest.sectors` lists the largest unmapped organizations.

| Table | One row is |
|---|---|
| `core.spending` | money planned or spent by a government body in a period (month, quarter or year) |
| `core.contracts` | one contract, at its latest value |
| `core.grants` | one grant or contribution agreement |
| `core.payments` | a payment to a named payee without contract detail |
| `core.staffing` | full-time equivalents of a program in a year, actual or planned |
| `core.finances` | a line of a financial statement or fiscal table that is not department spending: revenue, debt and interest of a whole government, tax breaks, Crown corporations, property tax, reserves, school boards. Each row has its `basis`; never added to `core.spending`, across sources, or to rows with `is_total` |
| `core.counts` | published counts that are not money: positions, people, social assistance cases |
| `core.attendance` | whether a council member was at a session of a meeting |
| `core.public_salaries` | one person on a public-sector salary disclosure for a year |
| `core.expenses` | an expense claimed by or for a named person or office |
| `core.donations` | one contribution to a party, riding association, candidate or contestant, without the donor's name |
| `core.lobbying_registrations`, `core.lobbying_subjects`, `core.lobbying_targets` | one lobbying registration; a subject it is about; an office it names |
| `core.lobbying_communications` | one official contacted on one day about one registration (Toronto), or named in one report (federal, from files [saved by hand](#files-saved-by-hand)) |
| `core.lobbying_funding` | a government whose money a lobbying client says it got or, in the federal registry, expects |
| `core.ethics_disclosures` | one gift, trip, recusal, order or penalty in an ethics registry |
| `core.bills`, `core.votes`, `core.vote_ballots` | a bill; a recorded vote; one member's vote |
| `core.infrastructure_projects` | one infrastructure project |
| `raw.auditor_reports` | titles, dates and addresses of the Toronto auditor general's reports, read or not (loader `reports.auditor_reports`) |
| `core.reference_series` | consumer price index and population, for real per-capita figures; transit trips by month |
| `core.document_reads`, `core.document_sections`, `core.document_findings`, `core.document_figures`, `core.document_projects` | a document read by a language model; one section, with its summary; one finding of an auditor, with its seriousness and sector; one amount; one capital project. Check the original before relying on any |

Query it directly with the DuckDB CLI or Python:

```
uv run python -c "import duckdb; print(duckdb.connect('data/tracker.duckdb', read_only=True).sql('select level, count(*) from core.contracts group by 1'))"
```

Rules that keep the numbers honest (see [`DESIGN.md`](DESIGN.md)):

- In `core.spending`, use one `source`, one `measure` and one `grain` per query. Different sources describe the same money at different breakdowns and must not be added together.
- Every way of counting a government's spending is defined once, in `export/sources.py`, and set side by side on the About page.
- Donations are private money and never added to spending. Leave out rows marked `counted_elsewhere` in a sum. Donors' names are only in schema `raw`, and must not be exported ([`DESIGN.md`](DESIGN.md), section 3.5).
- CanadaBuys contracts stay in schema `raw`: departments report many of the same contracts themselves, and nothing tells dependably which. The Contracts page shows them in a section of their own, on their own basis, and they are never added to the disclosed contracts.
- What a model read in a document stays in the `core.document_*` tables, with `basis = 'model_read'`. It is never added to spending, and its amounts are not added to each other: documents repeat the same figures.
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
| `/llms.txt` | the index: one line on every page and file, by what a reader wants to do |
| `/llms-full.txt` | every page in brief: its finding, main figures and sections, without tables |
| `/data/index.json` | the catalogue: every data file with its contents, governments, sources, licences, ways of counting, dates, size and schema |
| `/summaries/<page>.md` | each page in Markdown, with the basis, period and source of every figure; a long one is split into `/summaries/<page>/<section>.md` |
| `/schema/*.schema.json` | the JSON Schema of every data file, written by `npm run validate-data -- --schema` |
| `/sitemap.xml`, `/robots.txt` | the pages and summaries, for crawlers |

How to use them is in [`docs/data-access.md`](docs/data-access.md).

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
| `docs/` | how to read and reuse the published data; a list of all documents |
| `render.yaml` | how the site is hosted on Render; a change on `main` changes the live service |
| `sources.yaml` | every dataset the spiders pull |
| `consents.yaml` | written consents of publishers whose terms ask for one |
| `apis.yaml` | every official API looked at, with its limits and terms, and whether it is used |
| `tracker_scrapers/` | Scrapy project |
| `analysis/` | reads saved documents: settings, prompts, output formats |
| `ingest/` | loaders, schema, sector mapping |
| `export/` | queries that produce the site's JSON, and the files for programs |
| `web/` | static site (SvelteKit, ECharts, MapLibre) |
| `inventory/` | list of every source file with URL and checksum |
| `pipeline.py` | runs the steps above |
| `scratch/` | the maintainer's working notes, one-off scripts and logs; not in git, because it holds held data |

## Licences of the data

Most sources are published under the Open Government Licence of Canada, Ontario or Toronto. Others have terms of their own: some allow only non-commercial use, and a few ask for permission. The terms of each are in `LICENCES` in `export/sources.py`, on the site's About page and in the catalogue; the unclear ones are listed at the end of [`ACCESS_LOG.md`](ACCESS_LOG.md). This project republishes aggregates with attribution and links to each source.
