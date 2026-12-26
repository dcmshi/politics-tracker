# Reading and reusing the data

Every figure on the [site](https://public-money-tracker.onrender.com) can be read by a person or a program, without a key or an account. All files are static, and made together from one database on every export.

## Which file to open

| You want | Open |
|---|---|
| to know what there is | [`/llms.txt`](https://public-money-tracker.onrender.com/llms.txt): the index, with one line on every page and file |
| what each page finds, in one read | [`/llms-full.txt`](https://public-money-tracker.onrender.com/llms-full.txt): each page's finding, main figures and sections, and the ways of counting. No tables |
| one subject, with its tables, sources and cautions | `/summaries/<page>.md`, such as [`/summaries/federal.md`](https://public-money-tracker.onrender.com/summaries/federal.md) |
| rows to work with | `/data/<page>.json`, such as [`/data/federal.json`](https://public-money-tracker.onrender.com/data/federal.json) |
| to find a file by government, source or licence | [`/data/index.json`](https://public-money-tracker.onrender.com/data/index.json): the catalogue |
| the shape of a file | `/schema/<page>.schema.json`: its JSON Schema |

`<page>` is the same name in all three folders. The names are in the catalogue: `overview`, `federal`, `federal_finances`, `contracts`, `flags` and so on.

**Long summaries are split.** Where a page's summary would be longer than 40 KB, `/summaries/<page>.md` holds its opening, cautions and main figures, and lists a file for each section: `/summaries/<page>/<section>.md`. A section has the name of its field in the page's JSON. Each file stands on its own, with the rules for quoting and the licences of its sources.

**Long lists have files of their own**, such as `/data/ontario/school_boards.json`. Where there is one for each government, year or organization, the catalogue gives the address with the varying part in braces, `/data/explore/{level}/years/{year}.json`, and says where its values are.

## What is in a data file

- Dollars are Canadian, as plain numbers: `1250000`. Shares are fractions: `0.125` is 12.5%. Dates are `YYYY-MM-DD`.
- `null` means not published or not known. It is never zero.
- `meta.generated_at` is when the data was loaded. `answer` is the page's finding in a sentence, and `stats` its main figures.
- Every block names its `sources`. Each source has a `url`, the day it reaches (`as_of`), its limits (`caveat`) and how it counts money (`basis`).
- `differences` sets a figure beside the same subject counted other ways. Some have `steps`, the amounts that lead from a government's headline count to its final accounts, and `why`. `notes` are cautions, each about the block named in `about`.
- A series is a list of `[first day of the period, value]`. A year of the federal and Ontario governments starts on April 1, a year of the City on January 1. An event of kind `break` marks a day on which the way of counting changed: do not work out a change across it.

## The catalogue

`/data/index.json` has the project's `name`, `about`, `site` and `repository`, when it was made (`meta`), the `rules` for quoting a figure, the terms of all `licences`, and one entry in `files` for each data file or family of files:

| Field | Holds |
|---|---|
| `path` | its address, after `site`; a part in {braces} varies |
| `title`, `about` | what it holds |
| `page` | the page that shows it |
| `summary`, `summary_parts` | the Markdown of that page; the files of its sections, if it is split |
| `schema` | its JSON Schema |
| `names` | each varying part of `path`, and where its values are |
| `levels` | governments it covers: `federal`, `ontario`, `toronto` |
| `data_through` | the newest day any of its sources reaches |
| `sources` | see below |
| `files`, `bytes`, `largest_bytes` | how many files, their size together, and the largest |

Each of its `sources` has a `key` (its name in [`export/sources.py`](../export/sources.py)), `name`, `url`, `licence`, the years it `covers`, `data_through`, and `counted_as`: every way the file counts that source's money.

All sources, with their years and limits, are on the [About page](https://public-money-tracker.onrender.com/about/), also as [Markdown](https://public-money-tracker.onrender.com/summaries/about.md).

## Examples

The result of the federal government in its newest closed year, with curl and [jq](https://jqlang.org):

```
curl -s https://public-money-tracker.onrender.com/data/federal_finances.json \
  | jq '.stats[] | select(.key == "balance") | {label, value, period_label, counted_as: .source.basis.label, source: .source.url}'
```

The same in Python, with nothing to install:

```python
import json
from urllib.request import urlopen

SITE = "https://public-money-tracker.onrender.com"


def read(path):
    with urlopen(SITE + path) as answer:
        return json.load(answer)


page = read("/data/federal_finances.json")
balance = next(item for item in page["stats"] if item["key"] == "balance")
print(balance["label"], balance["value"], balance["period_label"])
print("Counted as", balance["source"]["basis"]["label"])
print("Source:", balance["source"]["name"], balance["source"]["url"])
```

Every data file about Ontario that may be used commercially under its open licence, from the catalogue:

```python
OPEN = {"Open Government Licence – Ontario"}
for file in read("/data/index.json")["files"]:
    licences = {source["licence"] for source in file["sources"]}
    if "ontario" in file["levels"] and licences and licences <= OPEN:
        print(file["path"], file["title"])
```

Every year of one organization, starting from the list of organizations:

```python
index = read("/data/explore/federal/index.json")
first = index["organizations"][0]
detail = read(f"/data/explore/federal/organizations/{first['id']}.json")
```

## Rules for quoting

They are in the catalogue under `rules` and at the top of every summary. In short: never add the three governments together, never add contracts or grants to spending, compare two figures only when they are counted the same way, and treat a signal under "Worth a closer look" as a question, not as proof of waste.

## Cite a figure

Name the publisher's source, the period and how the figure is counted, then "via Canada Public Money Tracker" with a link to the page. Give the day the data was loaded (`meta.generated_at`), as figures are revised:

> Federal net debt, March 31 of the year, counted as [the block's `basis`]. Source: [the source's `name` and `url`], via Canada Public Money Tracker, [address of the page], data loaded on [day].

Some publishers ask for words of their own. They are under `attribution` in the catalogue's `licences`, and at the end of each summary with the source filled in.

## Licences

The figures belong to their publishers, each under its own terms. Most are under an Open Government Licence or Statistics Canada's Open Licence, which allow any lawful use. Others allow only non-commercial use, and a few ask for permission. Look up the `licence` of each source of a file in the catalogue, and its terms under `licences`. This project is independent and non-commercial, and is not endorsed by any government.

## Limits

- **Web pages on other sites cannot read the files yet.** The host does not send the header that lets a browser do so (`Access-Control-Allow-Origin`). It is set in [`render.yaml`](../render.yaml) and waits to be applied. Scripts, notebooks and command-line tools are not affected.
- There is no query service: files are whole. Take the smallest one that holds what you need. Sizes are in the catalogue.
- Addresses can change when a page is split or renamed. The catalogue, `llms.txt` and the sitemap always have the present ones. A breaking change to the shape of a file raises `meta.schema_version`.
- Files change when the data is loaded again. Keep a copy of what you quote.
- What each source leaves out is in its `caveat`. Sources that could not be had are in [`ACCESS_LOG.md`](../ACCESS_LOG.md).

## Where the files come from

[`export/site.py`](../export/site.py) lists the site's pages and sections. From it, [`export/access.py`](../export/access.py) writes the catalogue, `llms.txt`, `llms-full.txt`, the sitemap and `robots.txt`, and [`export/summaries.py`](../export/summaries.py) the summaries, on every `uv run python -m export`. Nothing in them is typed by hand. The limits on their length are in [`export/config.py`](../export/config.py) (`SUMMARY_LIMIT`, `OVERVIEW_LIMIT`), and tests fail when one is passed. The schemas are written from [`web/src/lib/data/types.ts`](../web/src/lib/data/types.ts) by `npm run validate-data -- --schema`.
