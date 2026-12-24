# Contributing

Corrections, new sources and code changes are welcome, as [issues](https://github.com/dcmshi/politics-tracker/issues) or pull requests.

## Report a wrong figure

Open an issue with:

- the page, and the chart or table (the address bar keeps the year, department or member you picked)
- the figure shown, and what you think it should be
- a link to the published source that says so

Two figures for one thing can both be right when they are counted differently. Each chart says how it counts under "Counted as", and the About page sets the ways side by side. Known problems in the sources are in [`ACCESS_LOG.md`](ACCESS_LOG.md).

Do not put personal details in an issue or a file, beyond what the source publishes about a public office.

## Set up

You need [uv](https://docs.astral.sh/uv/) and Node.js 22.17 or newer.

```
git clone https://github.com/dcmshi/politics-tracker
cd politics-tracker
uv sync
cd web && npm install && cd ..
```

The site's data files are committed, so `cd web && npm run dev` works without downloading anything. The tests use small made-up files. Only loaders and exports run on real data need the raw files and the database: see [`README.md`](README.md) for the full pipeline, which takes hours the first time. `pipeline.py pull --only <spider>` fetches one part.

## Checks

Run these before opening a pull request. GitHub runs the same ones.

```
uv run ruff check
uv run ruff format --check
uv run ty check
uv run pytest
cd web
npm run check
npm run validate-data
npm run build
```

After changing a page, also run `npm run smoke` in `web/`. It opens every page of the built site in Chrome, at desktop and phone width, and fails on errors, blank charts and pages that are too wide.

## Rules for figures

- Never add or compare figures that are counted differently. Each source of dollars has a `basis` in `export/sources.py`, and the site prints it.
- Never add governments together: money passed from one to another is counted by both.
- Contracts and grants are commitments, not spending.
- Use what the publisher published. If a value is missing or unclear, say so on the page; do not guess, fill in or hide it.
- Do not type a figure into a page or a caution. It comes from the data, through `export/`.
- When a source changes what it counts, add the change to `BREAKS` in `export/config.py`, so no line or change is drawn across it.
- A signal is a reason to look closer, not proof of waste. It names programs, organizations and contracts, never people, and always gives the ordinary explanation.
- Record gaps, blocked files and odd values in `ACCESS_LOG.md`.

## Rules for spiders

- Obey each site's `robots.txt` and the delay it asks for. Do not turn off `ROBOTSTXT_OBEY`, and do not work around a block or a login.
- Keep the generic user agent. Do not put a name or an email address in it.
- A file that `robots.txt` keeps from the spiders is only listed. Fetching one with the browser step (`browser: true` in `sources.yaml`) is the maintainer's decision: ask in an issue first.
- Fetch only what changed. The shared pipeline does this; do not bypass it.

## Add to the project

Build into the shared structure. A special case for one source or one page will be asked to move there.

**A source.** Add the dataset to [`sources.yaml`](sources.yaml) under the spider that reads its publisher. Write a new spider in `tracker_scrapers/spiders/` only for a publisher none of them covers.

**A loader.** Add a function to the module in `ingest/` for its level or publisher, and to that module's `LOADERS`. It writes to the standard tables in `ingest/schema.sql`, or to schema `raw` when no table fits or its rows repeat another source. Add a test with a small made-up file in `tests/fixtures/`.

**Its description.** Add it to `SOURCES` in `export/sources.py`: name, link, licence, limits, and its `basis`. Add a basis to `BASES` if none fits. A source kept in schema `raw` also goes in `RAW_SOURCES` in `export/config.py`.

**A page section.** Put the query in `export/queries/`, build the block in `export/pages/`, declare its shape in `web/src/lib/data/types.ts`, and show it in the page with the existing chart components. Then run `npm run validate-data -- --schema` in `web/`, which rewrites the schemas the Python tests check, and add a test. [`web/README.md`](web/README.md) has the full steps under "Extending the site", also for signals, governments and the explorer.

Do not edit anything in `web/static/data/` by hand. Export it, and commit the files that changed.
