# Public Money Tracker: website

Static SvelteKit site. It reads pre-built JSON files and never touches the database.

## Run it

Needs Node 22.17 or newer.

```bash
npm install
npm run dev        # http://localhost:5173
npm run check      # type check
npm run build      # static files in build/
npm run preview    # serve build/ locally
```

Build for GitHub Pages at `https://<user>.github.io/politics-tracker/`:

```bash
BASE_PATH=politics-tracker npm run build                  # Git Bash, macOS, Linux
$env:BASE_PATH = 'politics-tracker'; npm run build        # PowerShell
```

Leave off the leading slash in Git Bash, which rewrites values that start with one.

## Data

The export step (`uv run python -m export` in the project root) writes one file per page to `static/data/`. Until a file exists, its page shows
`static/data/sample/<page>.json` under a "Sample data" banner. Every number and name in the samples is made up.

| Page | File |
|---|---|
| `/` | `overview.json` |
| `/federal` | `federal.json` |
| `/ontario` | `ontario.json` |
| `/toronto` | `toronto.json` |
| `/sectors` | `sectors.json` |
| `/contracts` | `contracts.json` |
| `/politicians` | `politicians.json` |
| `/flags` | `flags.json` |
| `/infrastructure` | `infrastructure.json` |
| `/about` | `about.json` |

`src/lib/data/types.ts` is the contract for these files: read its header first.

```bash
npm run validate-data                # check every file against the contract
npm run validate-data -- --schema    # also write schema/<page>.schema.json, for checking from Python
npm run sample-data                  # rewrite the samples
```

Files are read when the site is built, so rebuild after exporting. In dev, restart the server after adding a new file.

## Check the built site

```bash
npm run build && npm run smoke -- shots    # opens every page in headless Chrome, saves screenshots to shots/
```

It fails on console errors, failed requests, requests to other sites, charts that did not draw, and pages wider
than the screen. Use the same `BASE_PATH` for both commands.

## Where things are

| Folder | Contents |
|---|---|
| `src/lib/data` | The contract, the loader, election dates, CSV export |
| `src/lib/design` | Colours, type and spacing (`app.css`), number formats, series colours |
| `src/lib/charts` | Chart components; `ChartFrame` adds the title, table view and source footer |
| `src/lib/components` | Table, map, stat cards, flag badge, page shell |
| `src/routes` | One folder per page |
| `static/geo` | Boundaries: Toronto wards (City of Toronto, Open Government Licence), Canada and US (Natural Earth, public domain) |

The first three palette colours belong to the three governments, and the twelve sectors (the list in `ingest/sectors.py`)
have fixed colours: eight hues, a dark neutral for debt charges, and one grey for the rest. The order in
`app.css` was tested for colour blindness, so do not reorder it.
