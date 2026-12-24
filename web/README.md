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
| `/infrastructure` | `infrastructure.json`, and `infrastructure/<level>.json` for each government's list |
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

It scrolls through every built page first, because charts load as they come near the screen, and prints each page's height and the
position of its first chart. It fails on console errors, failed requests, requests to other sites, charts that did not draw, and pages wider
than the screen. Use the same `BASE_PATH` for both commands.

## Where things are

| Folder | Contents |
|---|---|
| `src/lib/data` | The contract, the loader, the governments (`levels.ts`), election dates, CSV export |
| `src/lib/design` | Colours, type and spacing (`app.css`), number formats, which colour each thing wears (`palette.ts`) |
| `src/lib/charts` | One component per kind of chart, each taking `data` as exported |
| `src/lib/charts/marks` | The drawn parts those share: columns, dot rows, 100% bars, small line panels |
| `src/lib/components` | Page shell, sections, folded record lists, table, map, flags |
| `src/routes` | One folder per page; `[level=level]` serves every government |
| `static/geo` | Boundaries: Toronto wards (City of Toronto, Open Government Licence), Canada and US (Natural Earth, public domain) |

## One way to do each thing

| Need | Use |
|---|---|
| A chart's title, table view, cautions and sources | `ChartFrame`, given the exported block |
| The sentence that states a finding | `headline`, written by `export/headlines.py`; null falls back to the topic title. Never type a figure into a page |
| Opening sentence, numbers, lead chart, section links | `PageShell`; sections link themselves |
| A caution about one chart | a note with `about` set to the block's field name; it is printed beside that chart |
| A change in how something is counted | `BREAKS` in `export/config.py`; lines are cut there and no change is worked out across it |
| Records known to be incomplete, or a period still running | `incomplete_before` and `partial_after` on the block; partial columns are hatched |
| A long list of records | `Browse`; one too long to embed in the page goes in its own file (`LISTS` in `export/pages/__init__.py`, `ListDataMap` in `types.ts`) and is passed as `remote` |
| Choosing a government | `LevelFilter`, offering only governments with rows; `all={false}` where their figures must not be mixed |
| Hover text on an HTML mark | the `data-tip` attribute; it may repeat a figure, never be the only place for it |
| Colour | `seriesCssColor(key)` or `seriesColor(theme, key)` |

ECharts draws the time lines, areas, treemap, flow and budget charts, and is downloaded only when one of them nears the screen
(`Chart.svelte`). The other charts are plain HTML and SVG positioned in percent, so they are in the page before any script
runs and need no measuring.

## Extending the site

**A chart.** Add its type to `types.ts` (extend `ChartBlock`), build the block in `export/pages/`, add its sentence to
`export/headlines.py`, and write a component in `src/lib/charts` around `ChartFrame`. Then run `npm run validate-data -- --schema`,
add it to `scripts/make-sample-data.mjs`, and add a test to `tests/test_site_sections.py`.

**A section of a page.** Put a `Section` in the page. On the government pages a section that not every government can fill is
a builder in `SECTIONS` in `export/pages/levels.py`; the page shows it when the block is not null.

**A government.** Add it to `GOVERNMENTS` in `export/config.py`, to `Level` and `PageDataMap` in `types.ts`, to `src/lib/data/levels.ts`
and `events.ts`, and give it a colour in `palette.ts`. The menu, its page, the filters and the comparison charts follow from those.

**A flag.** Put its threshold in `FLAG_RULES` in `export/config.py`, its rule in words in `KINDS` and its test in `export/pages/flags.py`,
and its name, meaning and ordinary explanation in `src/lib/components/flags.ts`.

## Colours

The first three palette colours belong to the three governments and mean nothing else, except inside sector charts. The twelve sectors
(the list in `ingest/sectors.py`) have fixed colours: eight hues, a dark neutral for debt charges, and one grey for the rest. The
order in `app.css` was tested for colour blindness, so do not reorder it. Everything that is neither a government nor a sector
uses one accent (`--mark`) and greys; spending and revenue are the two neutrals.
