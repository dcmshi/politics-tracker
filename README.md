# politics-tracker

Aggregates public spending data for the Government of Canada, the Government of Ontario and the City of Toronto, to show where tax dollars go, what politicians are paid and expense, and where spending looks inefficient.

Status: early. One source is wired up (Ontario Sunshine List, 2021 onward).

- `DESIGN.md` — goals, data sources (with verification status) and pipeline plan
- `TODO.md` — manual checks and build phases

## Setup

```
uv sync
```

## Pulling data

```
uv run scrapy list
uv run scrapy crawl ontario_sunshine -a years=2025
```

Files are saved under `data/raw/` (not committed).
