# Visualization build spec

Status: approved for build (all ten ranked changes plus the page fixes), 2026-12-24. Being implemented; this file is the requirements document.

Source: a design review of the site against the loaded data and published chart guidance (UK Government Analysis Function, FT Visual Vocabulary, Datawrapper, Urban Institute, graphical-perception research), plus a survey of JavaScript charting libraries. Figures quoted here were computed from the database on 2026-12-24 and are illustrations; the site must compute every number in the export step, never hard-code one.

## Library decision

Keep ECharts (Sankey, treemap, time series, bars), MapLibre (maps) and TanStack Table. For the new editorial chart forms (small multiples, dumbbell, dot strip, annotated lines, histogram with threshold lines, agreement grid) use LayerChart if it prerenders with adapter-static, works with our CSS-variable theming and adds a reasonable bundle cost; otherwise build them as small Svelte SVG components on d3 modules. Load ECharts lazily and tree-shaken. Highcharts is ruled out by its licence (free use excludes organizational contexts); React chart libraries would ship a second framework.

## What the data says

Facts from the data: 97 of ~349,000 federal contracts ($100M+, 2021-22 to 2025-26) hold 51% of value; <$25k contracts are 48% of count, 2% of value. Federal non-competitive share swings 10-39% by value but moves gently by count (27% in 2017-18 to 33% in 2025-26). March holds 24.7% of federal contract value but 9.7% of contracts (even month 8.3%). Party agreement is ~100% for nearly all MPs (81 of 81,682 ballots against party majority in the current Parliament).

Never sum: the three governments; Toronto operating + capital; contract/grant commitments + spending; Fiscal Monitor + InfoBase; Ontario quarterly + Public Accounts.

## Ranked changes
1. Headline captions: add `headline: string | null` to each chart block, generated in export/pages/* from the data; ChartFrame shows it as title and demotes the topic title to subtitle. Pattern "{Subject} {verb} {number} {since/in period}"; fall back to topic title.
2. "Where each $100 goes": latest sector_share values; one panel per government, same 0-50 axis, sorted, sector colours, value at bar end; phone: government switch. Lead chart of Overview. Say "per $100 spent" (not "of your taxes"). Toronto sector data includes public housing (see "One count per figure").
3. Contract size bands: new query — count, value, non-competitive value by band (<$25k, $25-100k, $100k-1M, $1-10M, $10-100M, $100M+), five complete years. Two bars per band: share of contracts vs share of dollars. Caption "97 contracts account for half the money." Footnote possible double count of jointly held deals. Lead chart of Contracts.
4. Break-aware lines: extend EventMarker.kind with `break`, plus incomplete_before / partial_after dates; TimeSeriesChart stops the line at a break, starts a new segment, shades incomplete spans with a text label. Apply to Ontario quarterly 2024-25 (FAO scope change), Toronto operating budget 2022 (Toronto Water), grants before 2018, public housing 2013.
5. Year-end chart: from existing month_profile; three small-multiple column charts (federal contracts, Toronto contracts, Toronto cards) by COUNT (cards exist by value only — label it), year-end month highlighted, 8.3% reference line. Replaces the flags bar chart of flag counts and the monthly value line.
6. Non-competitive share by count: add count share; two stacked panels (count, value), both from 0%, starting 2017-18, ACAN footnote. No dual axis.
7. MP spending strip: existing people rows; one dot per MP, jittered; switch total/travel/staff; median line and middle-80% band; search highlights one MP in words; party colour off by default; separate panels for senators and MPPs, never a shared axis; note remote ridings cost more.
8. Sunshine List histogram: new query — 2025 headcount in $10k bins, top-coded $300k+; lines at $100,000 and the inflation-adjusted threshold ($187,814); no names. Signature version: year slider 1996-2025 moving the adjusted line, counter 404,922 -> 28,133; respect reduced motion; final frame as default.
9. Party agreement grid + dissent list: for each party pair, share of votes where majorities matched, by Parliament; % printed in cells; list votes with most dissent; exclude Independents; Toronto grouped by council term. (Ontario ballots now DO have party — include Ontario.)
10. Results targets by year: raw.infobase_results status by year and department; 100% stacked bars (met / not met / not available / to be achieved), then department dot plot of % met with target counts, hide departments under ~10 targets.
Then: collapse long tables behind "Browse records"; in-page links.

## Page fixes
- Colour meaning: reserve teal/orange/purple for Federal/Ontario/Toronto only; neutral pair for spending/revenue; one accent + grey elsewhere (palette.ts).
- Alt text must state the finding, not repeat the title (Chart.svelte).
- Phones: pages are 21-24k px tall; first chart starts 852-4,096 px down (Flags worst). First screen = one-sentence answer, 3 numbers, lead chart. Shrink "Read this first" to one expandable line; put each caveat beside the chart it affects.
- Overview: lead with per-$100 bars, not the monthly series. Deficit as annual columns of revenue minus spending around zero.
- Federal (LevelPage.svelte): "Budget" means year-end authority in bars but department plan in table — rename "Approved by year-end" / "Planned at start". Finance treemap box coloured Health though half is debt and transfers — colour by program.
- Ontario: split quarterly line at 2024-25; move 382-row table below sector charts.
- Toronto: retitle "Police: budget and actual"; mark the 2022 break.
- PublicSalaries.svelte: delete stale sentence "Gaps are years not loaded yet" (all 30 years present); add histogram.
- Sectors: up to 12 charts with own y-axes — one dot plot first; shared-scale option; small multiples with shared y, one sector highlighted.
- Contracts: "per person" puts Toronto above Ottawa — default to total dollars, never per person across governments; bids as ordered bars (1, 2, 3, 4+) with "not stated" (58%) set apart; growth after award as dumbbell top 20.
- Politicians: MP dot strip and party grid instead of a wall of tables; no top-10 "spenders" list; never mix MPs, senators, MPPs on one axis.
- Flags: say "worth a closer look"; show threshold, measure and ordinary reason; no red, no "worst" rankings, no league table by flag count.
- Infrastructure (MapView.svelte): Federal and Toronto filters return nothing — remove; radius 5+17*sqrt over-sizes small projects; Eglinton Crosstown (2nd costliest) has no coordinates and is missing from map — add top-20 cost bars beside the map; replace ward choropleth (13% of plan) with bars led by "87% is not tied to a ward".

## Rules
Captions: finding first, then what/where/when/unit; no cause unless a source states it. Units: real per person for spending trends; per $100 for mix; nominal for budgets, contracts, grants; counts beside contract dollars. Label lines directly. Missing data: leave the gap AND label it. Partial years: hollow marker or lighter bar "to September", never in a change figure. Phones: up to 4 stacked small multiples, else selector; tooltips never hold essential facts. Accessibility: keep table view; never colour alone; keyboard access to chart selection.
Avoid: pie (9-11 sectors), dual axes, NOMINATE-style scatter (reads as ideology; in Canada first dimension is government vs opposition), log scales for lay readers (prefer labelled bands), treemap for "how much bigger", stacking the three governments.

### Forms and their jobs (added 2026-12-25)

From an audit of every chart on every page, on a desktop and a phone, in both themes.

- **Against a plan**: draw the difference, not the two amounts. On an axis of whole budgets, a department $5 billion under its approval looks the same as one on target. Both amounts stay in words under the name. Neither side is coloured as good or bad. Ordered by the difference.
- **Change by sector**: open on where each sector stood ten years ago and stands now, per person after inflation (`LinePanels`). The chart uses the rule of `long_run()` in `export/headlines.py`, so it shows what its headline says; a line cut by a change in counting starts at the cut and says so. "Every year" keeps the small multiples.
- **Monthly and quarterly lines** carry a 12-month (4-quarter) average in front of thin raw lines: a March peak is accounting, not a trend. No average is taken across a gap or a break.
- **Parts of a whole over time** are columns, one per period. Areas draw values between two years that nobody published, and cannot show a break. Breaks are dashed lines through the columns.
- **Governments of very different size** never share one axis of totals: each gets a plot and a scale of its own, and the chart says so. This is decided from the data (ten times or more) and only for governments; the two lines of the salary list differ as much, and that gap is the point.
- **Did the cost rise, or did fewer people use it?** Both as a share of one year, in two panels on one scale, never on two axes; the cost also after inflation. The cost for each use is a chart of its own. A comparison with other places is an order by that cost with the reason it is not a ranking of how well they are run, and names who was left out and why.
- **Extreme years** are drawn in full by default. Where one or two years are three times the middle one and the line came back, the reader can scale to the usual years; the others are then marked at the edge with their value. No broken axes and no log scales.
- **Organizations by size** open on ranked bars with each one's largest program; the boxes are the second view. The sector colours pass the colour-blindness check only between neighbours in a stack, and boxes put any two side by side.
- **Flows** become two lists of bars, money in and money out, where the screen is too narrow for the diagram.
- **Years on an axis** stand under their own values and carry their own names ("2025–26"). Years that start on different days (April, January) are read together, each under its own name.
- **The pandemic years** are outlined and named behind every line about one government. The span is in `governments.json`, from `PANDEMIC_YEARS`. It is a mark, not an explanation.
- **Reading values**: every chart answers to a pointer, a finger and the arrow keys. The tooltip of a line gives the period, every line's value, the unit and how it is counted. Small multiples read the same year in every panel.
- **Debt, revenue and other whole-government accounts** (`export/pages/finance_sections.py`): what is held on a day (debt, reserves, taxes owed) and what moves in a year (interest, revenue, write-offs) never share a plot. Interest rates of the day get a small plot of their own, never a second axis. A line stops at each change the publisher's footnotes name, for the lines it touches only.
- **Kinds of revenue** are shares of the whole as small multiples, not a stack: there are more kinds than colours that can be told apart, and sixty columns do not fit a phone.
- **A part to notice in a stack** wears the accent and the rest greys, as taxes owed for over five years do.
- **A ranking of names is never led by an amount without one.** What goes to withheld, blank or many names can be larger than any name's and would shrink every bar. It is listed beside the bars (`NotNamed`), in the Contracts page's rankings and the explorer's lists of payees alike; in the explorer the bars and this list together add up to the step. Batch reports of grants have a chart of their own.
- **Detail is folded.** A section shows its leading chart and names the others on one line (`Fold`). Lists of organizations open on ten bars.
- **Attendance** is shown as the middle member of each term with the range of most members. Members are listed in order of name, in a file of its own, never ranked or named in a sentence.
- **Colour checks** (validator of the `dataviz` skill, 2026-12-25): the three governments pass in any order in both themes (worst pair 10.9 light, 12.9 dark; at least 8 is needed). The eight sector hues pass in stack order (13.5 and 11.4). In any order they fail (1.8 and 1.0), so do not use them in maps, scatter plots or small multiples. The greys fail the chroma test by design: they mean "context".

- **Money in politics** (`export/pages/politics_money.py`): parties are bars in the accent and small multiples on one scale, never in party colours, which mean nothing else on this site. Changes in the law on who may give cut the lines. Contributions (private) and public support never share a chart. Kinds of recipient are never stacked: they pass money to each other.
- **What members bought and declared** (`export/pages/member_records.py`): sums of all members in charts, one member at a time by name, with the middle member beside each figure. The only list by amount is one of purchases, not of people. Declarations are counts, with the ordinary explanation beside them, in a section apart from votes and purchases.
- **Several changes in counting close together** are marked by their years above stacked columns, one a step higher; the notes below start with the year.

`npm run validate-data` also checks what a chart needs of its data: dates ascend, stacked parts cover the same periods, are never negative and are counted one way.

### One count per figure (added 2026-12-24)

- Every total, share, per-person figure and change names how it is counted, with the total a share is of. The words come from `BASES` in `export/sources.py`, never from a page.
- Where a page counts a government another way than its headline total, the note "Why other figures on this site differ" sits at that spot, made from the definitions and the amounts. The chart of the headline total itself has one too. Where a government has final accounts, the note says what takes the headline's count to them. No free-text notes about this.
- One treatment per subject. Toronto's actual spending leaves out depreciation and includes public housing on every page; only the filed yearly accounts, which set revenue beside spending, keep depreciation. Both changes in how housing is counted (2013, 2023) cut the lines they touch.
- An advance contract award notice is neither a competition nor the absence of one: always its own band, and the no-competition signal gives the figure both ways.
- Text never states which years exist or how many records are affected: the export reads that from the data. A record dated after it was loaded moves no "data through" date or newest year.
- Governments may be added together only with a source that takes out the transfers between them (Statistics Canada table 10-10-0005).

## Drill-down and accountability (added 2026-12-24)

Owner request: drill down to see spending by category, investigate waste and over-budget initiatives, and tie it back to parties, bills and MPs.

### Drill-down ("Explore")

One explorer, the same for each government, that goes from the whole to a single record without ever changing what is being counted:

| Step | Federal | Ontario | Toronto |
|---|---|---|---|
| 1. Sector | 12 sectors | 12 sectors | 12 sectors |
| 2. Organization | department or agency | ministry | division or agency |
| 3. Program | program (GC InfoBase) | program (FAO / Public Accounts) | service (operating budget) |
| 4. What it was spent on | standard object: salaries, transfers, professional services | payment type | expenditure category |
| 5. Records | contracts, grants | payments to named payees | contracts, consulting payments, capital projects |

Rules:
- Steps 1-4 are spending for one fiscal year from one source; step 5 is commitments or payments and is labelled as a different measure, never added to the steps above.
- Every step shows: amount, share of its parent, change from the previous year in real terms, and planned or approved amount beside actual where both exist.
- A year selector applies to the whole path. The path is in the URL so a view can be shared.
- Where a level does not exist for a government (for example Toronto actuals by program), the explorer says so instead of showing a different measure in its place.

Beside the steps, a federal organization also has (added 2026-12-24):

- **Staff**: full-time equivalents, actual and planned, and personnel spending for each one. Total spending is never divided by staff, since most of it can be money passed on. Every year is shown, on an axis from zero (owner's decision, 2026-12-24). The page names the years far above the usual or resting on very few staff and says why; only a year with no staff at all has no figure, and the page says that too.
- **Who was paid**: transfer payments and professional services from the Public Accounts, by their own program or type of service, then the ten largest payees, with the other named payees as one bar and the unnamed ones listed beside the bars, so that all of it adds up. It is reached from the records, has its own years (from 2002-03) and is never a step of the spending. A year before 2009-10 always says that it lists only payments of $100,000 or more.

The Contracts page also has a section for **the central buying department** (added 2026-12-24): the share of its CanadaBuys contracts awarded without competition, by number and by value, since 2009-10, and how many there were. It is another source than the disclosed contracts and shares many of them, so it has its own basis (`central_contracts`), its own charts, and no sum or line in common with them.

Ontario's plans for 2016-17 to 2019-20 are the Estimates, set beside the audited accounts, which count the same way. Later years keep the accountability office's plan beside its own actual figure.

### Over-budget and waste investigation

A "Worth a closer look" view that ranks initiatives, not people, and always shows the ordinary explanation beside the signal:

| Signal | Measure | Source |
|---|---|---|
| Over plan | actual above planned or approved spending, in dollars and percent, with the years it recurred | GC InfoBase programs; FAO; Toronto police |
| Unspent | approved money not spent (lapse) | GC InfoBase authorities vs expenditures |
| Contract growth | value now against value at award | federal contracts |
| No competition | share of contracts awarded without competition, by count and value | federal and Toronto contracts |
| Single bid | competitive contracts that drew one bid | federal contracts |
| Results missed | targets not met, by program | GC InfoBase results |
| Late projects | past target date and not complete | Ontario Builds |
| Fares below their past | share of transit running costs paid by fares, against the service's own average before the pandemic; the margin is what 1 in 20 yearly changes reached then | municipalities' yearly returns |
| Trips above their peers | cost of a transit trip beyond fares, in the highest quarter of Ontario's larger services in the year | the same |
| Auditor findings | findings with dollar amounts | auditor general reports (needs the PDF analysis step) |

Each initiative gets a page section listing every signal that applies to it, the amounts, the trend over years, and links into the explorer and to the records behind it. Signals are thresholds, not verdicts.

### Tying it back to parties, bills and members

What can honestly be linked, and how:

| Link | Meaning | Data needed |
|---|---|---|
| Government of the day | which party (or mayor) held office in each fiscal year, shown as a band on every time series and as a column in the explorer | terms of governments and first ministers: federal, Ontario, Toronto mayors |
| Responsible minister | who held the portfolio for each department and period | ministries by date (federal: Library of Parliament; Ontario: cabinet lists) |
| Money bills | the appropriation, supply and budget implementation bills that authorized each year's spending, with their recorded votes by party and by member | bills and votes already loaded; a mapping from bill to fiscal year and, for supply bills, to the departments in their schedules |
| How each member voted on money bills | per MP, MPP and councillor: votes on budgets and supply | ballots already loaded |
| Money to a riding | grants and contributions by federal riding, shown with the MP and party that held the riding at the time | grants by riding (loaded); members by riding and date |
| Member's own costs | pay and office expenses | loaded |

What must not be implied:
- A department's spending is not one MP's doing; show "who was responsible" (government, minister) separately from "who voted for the money" (members on money bills).
- A government inherits commitments: over-budget programs and contract growth are attributed to the fiscal year they occurred in, with the awarding year shown too.
- Riding totals reflect where recipients are based, not an MP's influence; national organizations headquartered in a riding inflate it.
- Party comparisons across periods must use real per-capita figures and mark elections, minority governments and the pandemic years.

### Outputs

`uv run python -m export --only explore,flags,votes,ridings,governments` writes these under `web/static/data/`. Shapes are in `web/src/lib/data/types.ts`. They need the tables made by `ingest/accountability.py`; without them the files hold nulls.

| File | Contents |
|---|---|
| `explore.json` | the governments that can be explored and their newest year |
| `explore/<level>/index.json` | which steps exist in which years, what is missing, every organization with its former names |
| `explore/<level>/years/<year>.json` | steps 1 and 2, with the governments of that year and each organization's ministers |
| `explore/<level>/organizations/<id>.json` | steps 3 to 5 for every year of one organization, and its signals |
| `explore/<level>/payees/<id>.json` | who one organization paid, by payment program and year (federal) |
| `explore/<level>/separate/<key>.json` | accounts that count differently (Toronto's actual spending by service) |
| `flags.json` | every initiative with a signal, and the rule, amounts and ordinary reason for each |
| `votes.json` | how each party voted on public money, by fiscal year or council term |
| `votes/<level>.json` | every money bill and vote, by party and by member |
| `ridings.json` | federal grants by riding, with the member who held it on the day |
| `governments.json` | who governed when, for bands behind time series |

A step's children add up to it, except step 5. A government is described in `EXPLORERS` (`export/pages/explore.py`), a signal in `SIGNALS` (`export/signals.py`), and names, ministers and ridings in `ingest/seeds/`; adding one is adding an entry. Show each file's `cautions` or `notes` with its figures.
