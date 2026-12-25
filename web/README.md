# Canada Public Money Tracker: website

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

The export step (`uv run python -m export` in the project root) writes one file per page to `static/data/`, embedded in the page when the
site is built, and folders of files the site fetches when a reader gets to them. Until a page's file exists, it shows
`static/data/sample/<page>.json` under a "Sample data" banner. Every number and name in the samples is made up.

| Page | File |
|---|---|
| `/` | `overview.json` |
| `/federal` | `federal.json`, and `federal/`: `written_off`, `losses`, `tax_measures`, `crown_corporations` |
| `/ontario` | `ontario.json`, and `ontario/school_boards.json` |
| `/toronto` | `toronto.json` |
| `/explore` | `explore.json`, and `explore/<level>/`: `index`, `years/<year>`, `organizations/<id>`, `payees/<id>`, `separate/<key>` |
| `/sectors` | `sectors.json` |
| `/contracts` | `contracts.json` |
| `/infrastructure` | `infrastructure.json`, and `infrastructure/<level>.json` for each government's list |
| `/transportation` | `transportation.json` |
| `/health` | `health.json` |
| `/flags` ("Worth a closer look") | `flags.json` |
| `/politicians` | `politicians.json`, and `politicians/`: lists, and `members/<file>` about each MP and senator |
| `/money-in-politics` | `politics_money.json`, and `politics_money/ridings.json` |
| `/votes` | `votes.json`, and `votes/<level>.json` with every measure, vote and ballot |
| `/ridings` | `ridings.json` |
| `/about` | `about.json` |
| any page with a line over time | `governments.json`, for the bands that show who governed |
| none: for programs | `index.json`, the catalogue of all the others |

`src/lib/data/types.ts` is the contract for these files: read its header first. `PageDataMap` and `FileDataMap` at its end name every file.

```bash
npm run validate-data                # check every file against the contract
npm run validate-data -- --schema    # also write static/schema/, which the Python tests check the export against
npm run sample-data                  # rewrite the samples
```

`validate-data` also checks that the catalogue and `llms.txt` match the files there are. Beside `data/`, the export writes `static/summaries/`,
`llms.txt`, `sitemap.xml` and `robots.txt` (`export/access.py`), from the list of pages and sections in `export/site.py`.

Files are read when the site is built, so rebuild after exporting. In dev, restart the server after adding a new file.

## Check the built site

```bash
npm run build && npm run smoke -- shots    # opens every page in headless Chrome, saves screenshots to shots/
```

It scrolls through every built page first, because charts load as they come near the screen, and prints each page's height and the
position of its first chart. It also opens views behind a choice (a department, a member, each signal), picked from the data. Then it uses the search, the menu and the addresses they lead to. It fails on console errors, failed requests, requests to other sites, charts that did not draw, and pages wider
than the screen. Use the same `BASE_PATH` for both commands.

## Hosting

Render builds the site from `main` as described in `render.yaml` in the project root. The headers there let pages on other sites read
`/data`, `/schema`, `/summaries` and `llms.txt`; the build itself cannot set them.

## Where things are

| Folder | Contents |
|---|---|
| `src/lib/data` | The contract, the loader, the governments (`levels.ts`), who governed when, choices kept in the address (`query.svelte.ts`), CSV export |
| `src/lib/design` | Colours, type and spacing (`app.css`), number formats, which colour each thing wears (`palette.ts`) |
| `src/lib/charts` | One component per kind of chart, each taking `data` as exported |
| `src/lib/charts/marks` | The drawn parts those share: named bars, columns, dot rows, 100% bars, small line panels |
| `src/lib/components` | Page shell, sections, folded record lists, table, map, the explorer, signals, votes |
| `src/routes` | One folder per page; `[level=level]` serves every government |
| `static/geo` | Boundaries: Toronto wards (City of Toronto, Open Government Licence), Canada and US (Natural Earth, public domain) |

## One way to do each thing

| Need | Use |
|---|---|
| A chart's title, table view, cautions and sources | `ChartFrame`, given the exported block |
| The sentence that states a finding | `headline`, written by `export/headlines.py`; null falls back to the topic title. Never type a figure into a page |
| Opening sentence, numbers, lead chart, section links | `PageShell`; sections link themselves |
| How a figure is counted | `basis` on its source, from `BASES` in `export/sources.py`; `CountedAs` prints it in every `ChartFrame`, `StatCard` and opening sentence. Put what a share is of in `wholes` |
| Why two figures for one thing differ | `differences`, made by `explain()` in `export/counts.py`; `BesideNotes` prints them beside the block. Never a note written by hand |
| A caution about one chart | a note with `about` set to the block's field name; it is printed beside that chart |
| A change in how something is counted | `BREAKS` in `export/config.py`, with the sentence that explains it; lines are cut there, the sentence is printed below, and no change is worked out across it |
| Which years a source covers, or a count of affected records | `Database.coverage` and `export/facts.py`: a caveat names a `{placeholder}`. Never typed |
| Records known to be incomplete, or a period still running | `incomplete_before` and `partial_after` on the block, with `incomplete_series` when only one line is incomplete; partial columns are hatched |
| The day of a vote | `voteDay` in `web/src/lib/data/vote-days.ts`: the day, the meeting's days, or "Likely ..." |
| Records without a vendor, recipient or payee | `apart` of the ranking, with "... not stated" |
| Records that may be listed twice | `possible_duplicate_of` in the row, in a column "May be the same as" |
| A long list of records | `Browse`; one too long to embed in the page goes in its own file and is passed as `remote` |
| Charts that only add detail to a section | `Fold`: one line that names them, drawn when opened. A section keeps one leading chart, two at most, outside it. The smoke test opens every fold |
| A file fetched when it is needed | `LISTS` in `export/pages/__init__.py`, `FileDataMap` in `types.ts`, `loadFile` in `load.ts` |
| A choice worth sharing (a year, a department, a member) | `Query`: it lives in the address after `?`. Read it with `get`, change it with `set`, or make a link with `href`. Pages are built without an address, so every choice needs a default |
| A link to a view on another page | `withQuery(resolve('/explore'), { gov, year, org })` |
| Named bars | `marks/Bars`; give a bar an `href` to make it a step down |
| Who governed, behind a line | `level` on `TimeSeriesChart`. Bands are grey: a party's colour would read as a government or a verdict |
| Who was responsible in a year | `InOffice`. Never in the same block as how members voted |
| Choosing a government | `LevelFilter`, offering only governments with rows; `all={false}` where their figures must not be mixed |
| A name from a register or an expense report (who gave, who was paid) | `organization()` in `export/private.py`, in the export: it lets a name through only when it shows an organization. The site never gets the others, and says so in the source's caveat |
| Figures that could show what one person gave | folded into "others", or left out, under `FEWEST_CONTRIBUTIONS` in `export/config.py`. Never only hidden by the page |
| Hover text on an HTML mark | the `data-tip` attribute; it may repeat a figure, never be the only place for it. Attach `marks/roving` to the marks' parent, so the arrow keys read them one by one |
| A small line plot, or several on one time axis | `marks/LinePanel`; bind `at` so that all of them read the same period |
| Parts of a whole over time | `StackedAreaChart`: one column per period |
| Dollars for one of something, such as a trip | the unit `cad_each`, which keeps the cents |
| Two measures of different size, compared by how they moved | each as a share of one year, in `StackedLineCharts`: two panels on one scale. Never two axes |
| Lines too different in size for one scale | `LinePanels` with `own` |
| Spending against a plan | `BudgetVsActualBars`: the difference, either side of zero |
| Something worked out from a line's points | a function in `src/lib/charts/series.ts`, with a test in `tests/series.test.ts` (`npm test`) |
| The site's name and address, what it covers, the line saying it is independent, or a link to the repository | `src/lib/config.ts`, the one place each is written |
| A page in the menu | an entry in `src/lib/nav.ts`: its group, its name and one line about it. The menu, the search and, when it has a question (`ask`), the ways in on the overview follow |
| Something a reader can look up by name | a kind in `SEARCH_KINDS` (`src/lib/data/search.ts`) and its entries in `src/routes/search.json/+server.ts`, which makes the list from the data files when the site is built. Never private people |
| Opening the search from a page | `searchBox.open(text)` |
| A headline number | `StatCard`: how it is counted is always in view, and opens to the definition, the total and the source |
| A table wider than the screen | `ScrollArea`, which `DataTable` uses: keyboard scrolling, a shaded edge where more is hidden, headings that stay |
| Filters beside the main one | `MoreFilters`: one button on a phone |
| Height of anything to press | `--tap` in `app.css`, 44 px where fingers do the pressing |
| Links to a page's JSON and Markdown | `PageFiles`, which `PageShell` puts at the end of every page |
| The title, description, address and preview image of a page | `PageHead`, which `PageShell` fills in |
| The picture a shared link shows | `static/preview.png`, one for every page. `npm run preview-image` redraws it from `config.ts`, `app.css` and the leaf |
| The maple leaf | `MapleLeaf`, drawn from `src/lib/design/maple-leaf.ts`, as are the tab icon and the preview image |
| A government's flag | `LevelFlag`, an addition to the government's colour, never in place of it. `src/lib/design/flags.ts` lists the flags; `src/lib/assets/flags/README.md` records whose drawings they are, the terms, and why Toronto's is missing. No government's logo, wordmark or signature |
| A government's name in a table or a key | `LevelTag`: colour, name and flag |
| Colour | `seriesCssColor(key)` or `seriesColor(theme, key)` |

ECharts draws the time lines, areas, treemap, flow and budget charts, and is downloaded only when one of them nears the screen
(`Chart.svelte`). The other charts are plain HTML and SVG positioned in percent, so they are in the page before any script
runs and need no measuring.

## Extending the site

**A chart.** Add its type to `types.ts` (extend `ChartBlock`), build the block in `export/pages/`, add its sentence to
`export/headlines.py`, and write a component in `src/lib/charts` around `ChartFrame`. Then run `npm run validate-data -- --schema`,
add it to its page in `export/site.py` for the Markdown summary and to `scripts/make-sample-data.mjs`, and add a test to `tests/test_site_sections.py`. `run_export` in the tests checks every file it writes.

**A section of a page.** Put a `Section` in the page. On the government pages a section that not every government can fill is
a builder in `SECTIONS` in `export/pages/levels.py`; the page shows it when the block is not null.

**A government.** Add it to `GOVERNMENTS` in `export/config.py`, to `Level` and `PageDataMap` in `types.ts`, to `src/lib/data/levels.ts`,
and give it a colour in `palette.ts`. If its terms allow, add its flag to `flags.ts`. The menu, its page, the filters and the comparison charts follow from those.

**A source of dollars.** Describe it in `SOURCES` in `export/sources.py` with a `basis`; add one to `BASES` if none fits. If it counts a government's
whole spending, give the basis its `source` and add it to `ways` in `export/config.py`: totals, notes and the About page follow. A source that
fills no core table also goes in `RAW_SOURCES`.

**A signal.** Put its threshold in `SIGNAL_RULES` in `export/config.py` and a query in `export/queries/signal_<name>.sql`, then add an entry to
`SIGNALS` in `export/signals.py`: name, measure, rule in words, ordinary reason, and which source it runs on. The closer-look page, its
filters and the explorer pick it up from the data; the site has no list of its own. A line that is not a program goes in
`ingest/seeds/signal_exclusions.csv`.

**A step, source or kind of record in the explorer.** Change the government's entry in `EXPLORERS` in `export/pages/explore.py`. What a
government does not publish goes in `missing`, under the step where a reader would look for it. Payments listed under programs of their own
take `by`, `parts` and `noun` in place of a query, and get a file of their own (`export/pages/payees.py`); a source of staff goes in `staff`.

**A kind of money bill.** Add its pattern in `ingest/accountability.py` (`KINDS` and the rules below it).

## Colours

The first three palette colours belong to the three governments and mean nothing else, except inside sector charts. The twelve sectors
(the list in `ingest/sectors.py`) have fixed colours: eight hues, a dark neutral for debt charges, and one grey for the rest. The
order in `app.css` was tested for colour blindness, so do not reorder it. Everything that is neither a government nor a sector
uses one accent (`--mark`) and greys; spending and revenue are the two neutrals.

Canadian red (`--brand`, `--flag-red`) is for the leaf only; flags are files with colours of their own. In a chart or beside a signal it would read as a verdict.
