## What changes, and why

<!-- For a figure: before, after, and a link to the published source. No personal details. -->

## Checks

- [ ] `uv run ruff check` and `uv run ruff format --check`
- [ ] `uv run ty check`
- [ ] `uv run pytest`
- [ ] in `web/`: `npm run check`, `npm run validate-data`, `npm run build`
- [ ] in `web/`, if a page changed: `npm run smoke`

## Rules

- [ ] No figure is typed by hand, and nothing generated is edited (`web/static/data`, `summaries`, `schema`)
- [ ] Every new figure has a source, a period and a `basis`
- [ ] Governments are not added together, nor contracts or grants to spending
- [ ] Spiders obey `robots.txt` and the site's delay
- [ ] The site's data files are exported again, or this says that they need to be:
