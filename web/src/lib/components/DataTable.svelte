<script module lang="ts">
	import type { Unit } from '#lib/data/types.ts';

	export interface Column<Row> {
		key: keyof Row & string;
		label: string;
		/** Default 'text'. 'link' shows `label` text pointing at the row's URL. */
		format?: Unit | 'cad_compact' | 'text' | 'date' | 'level' | 'link' | 'yes_no';
		/** Sort by another field, e.g. a date behind a period label. */
		sortKey?: keyof Row & string;
		/** Drawn by the table's `cell` snippet. CSV and search still use the raw value. */
		custom?: boolean;
		/** Let long text use more width. */
		wide?: boolean;
		/** Leave the column out when no row has a value. */
		optional?: boolean;
		/** Turn a stored code into words, for display, search and CSV. */
		map?: Record<string, string>;
	}
</script>

<script lang="ts" generics="Row extends object">
	import {
		columnFilteringFeature,
		createFilteredRowModel,
		createPaginatedRowModel,
		createSortedRowModel,
		createTable,
		globalFilteringFeature,
		rowPaginationFeature,
		rowSortingFeature,
		tableFeatures,
		type ColumnDef
	} from '@tanstack/svelte-table';
	import { untrack, type Snippet } from 'svelte';
	import { downloadCsv, slug, type CsvValue } from '#lib/data/csv.ts';
	import { LEVELS } from '#lib/data/levels.ts';
	import type { Level, SourceRef } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import EmptyState from './EmptyState.svelte';
	import LevelTag from './LevelTag.svelte';
	import ScrollArea from './ScrollArea.svelte';
	import SourceFooter from './SourceFooter.svelte';

	interface Props {
		columns: Column<Row>[];
		/** Null means the data is not loaded yet. */
		rows: Row[] | null | undefined;
		/** Names the table and the CSV file. */
		caption: string;
		/** Rows in the database, when `rows` was cut short. */
		totalRows?: number;
		sources?: SourceRef[];
		pageSize?: number;
		/** Search box hint. */
		searchLabel?: string;
		cell?: Snippet<[Row, Column<Row>]>;
	}
	let {
		columns: offered,
		rows,
		caption,
		totalRows,
		sources,
		pageSize = 25,
		searchLabel = 'Search this table',
		cell
	}: Props = $props();

	const columns = $derived(offered.filter((c) => !c.optional || rows?.some((r) => (r[c.key] ?? null) !== null)));

	const NUMERIC = new Set(['cad', 'cad_each', 'cad_compact', 'minutes', 'percent', 'points', 'times', 'count']);
	const isNumeric = (c: Column<Row>) => NUMERIC.has(c.format ?? 'text');

	/** Why a name is not there, where the file says so in `<key>_missing`. */
	const whyMissing = (row: Row, c: Column<Row>) => (row[c.key] === null ? ((row as Record<string, unknown>)[`${c.key}_missing`] as string | undefined) : undefined);

	/** What a reader sees in the cell, as text. */
	function text(row: Row, c: Column<Row>): string {
		const v = row[c.key];
		if (v === null || v === undefined || v === '') return whyMissing(row, c) ?? fmt.NO_VALUE;
		switch (c.format) {
			case 'cad':
				return fmt.cadFull(v as number);
			case 'cad_each':
				return fmt.byUnit(v as number, 'cad_each');
			case 'cad_compact':
				return fmt.cadCompact(v as number);
			case 'percent':
				return fmt.percent(v as number);
			case 'points':
			case 'times':
			case 'minutes':
				return fmt.byUnit(v as number, c.format);
			case 'count':
				return fmt.number(v as number);
			case 'date':
				return fmt.date(v as string);
			case 'level':
				return LEVELS[v as Level]?.label ?? String(v);
			case 'yes_no':
				return v ? 'Yes' : 'No';
			default:
				return c.map?.[String(v)] ?? String(v);
		}
	}

	const features = tableFeatures({
		columnFilteringFeature,
		globalFilteringFeature,
		rowSortingFeature,
		rowPaginationFeature,
		filteredRowModel: createFilteredRowModel(),
		sortedRowModel: createSortedRowModel(),
		paginatedRowModel: createPaginatedRowModel()
	});
	type Def = ColumnDef<typeof features, Row>;

	const collator = new Intl.Collator('en-CA', { numeric: true, sensitivity: 'base' });
	const defs: Def[] = $derived(
		columns.map((c) => ({
			id: c.key,
			// undefined, unlike null, always sorts last.
			accessorFn: (row: Row) => row[c.sortKey ?? c.key] ?? undefined,
			header: c.label,
			sortUndefined: 'last' as const,
			sortDescFirst: isNumeric(c) || c.format === 'date',
			sortFn: (a: { getValue: (id: string) => unknown }, b: { getValue: (id: string) => unknown }, id: string) => {
				const x = a.getValue(id);
				const y = b.getValue(id);
				return typeof x === 'number' && typeof y === 'number' ? x - y : collator.compare(String(x), String(y));
			}
		}))
	);
	const byKey = $derived(new Map(columns.map((c) => [c.key as string, c])));

	const table = createTable({
		features,
		get columns() {
			return defs;
		},
		get data() {
			return rows ?? [];
		},
		initialState: { pagination: { pageIndex: 0, pageSize: untrack(() => pageSize) } },
		getColumnCanGlobalFilter: () => true,
		// Match what is shown on screen, so "$1,200" and "Ontario" both work.
		globalFilterFn: (row, id, query: string) => {
			const c = byKey.get(id);
			return !!c && c.format !== 'link' && text(row.original, c).toLowerCase().includes(query);
		}
	});

	let search = $state('');
	$effect(() => {
		const q = search.trim().toLowerCase();
		untrack(() => {
			table.setGlobalFilter(q || undefined);
			table.setPageIndex(0);
		});
	});

	const matching = $derived(table.getSortedRowModel().rows);
	const pageRows = $derived(table.getRowModel().rows);
	const paging = $derived(table.atoms.pagination.get());
	const sorting = $derived(table.atoms.sorting.get());
	const from = $derived(matching.length ? paging.pageIndex * paging.pageSize + 1 : 0);
	const to = $derived(Math.min(matching.length, (paging.pageIndex + 1) * paging.pageSize));
	const count = (n: number) => n.toLocaleString('en-CA');

	const direction = (key: string) => {
		const s = sorting.find((x) => x.id === key);
		return s ? (s.desc ? 'descending' : 'ascending') : 'none';
	};

	/** Every row matching the search, in the current order, across all pages. */
	function exportCsv() {
		downloadCsv(
			slug(caption),
			columns.map((c) => c.label),
			matching.map((r) =>
				columns.map((c) => {
					const v = (whyMissing(r.original, c) ?? r.original[c.key]) as CsvValue;
					return c.map && typeof v === 'string' ? (c.map[v] ?? v) : v;
				})
			)
		);
	}
	/** Text this long gets a wide column, or one cell would make its row a screen tall. */
	const LONG = 160;
	const safe = (url: unknown) => typeof url === 'string' && /^https?:\/\//.test(url);
</script>

{#if !rows}
	<div class="card"><EmptyState kind="missing" /></div>
{:else}
	<div class={["card", { framed: !!sources }]}>
		<div class="tools">
			<label>
				<span class="visually-hidden">{searchLabel}</span>
				<input type="search" placeholder={searchLabel} bind:value={search} />
			</label>
			<button class="btn" onclick={exportCsv} disabled={!matching.length}>
				Download CSV ({count(matching.length)} {matching.length === 1 ? 'row' : 'rows'})
			</button>
		</div>

		<ScrollArea label={caption} tall>
			<table>
				<caption class="visually-hidden">{caption}</caption>
				<thead>
					<tr>
						{#each columns as c (c.key)}
							{const dir = $derived(direction(c.key))}
							<th scope="col" class={{ num: isNumeric(c) }} aria-sort={dir}>
								{#if c.format === 'link'}
									{c.label}
								{:else}
									<button onclick={() => table.getColumn(c.key)?.toggleSorting()}>
										{c.label}<span class={["arrow", { active: dir !== 'none' }]} aria-hidden="true">{dir === 'ascending' ? '▲' : '▼'}</span>
									</button>
								{/if}
							</th>
						{/each}
					</tr>
				</thead>
				<tbody>
					{#each pageRows as r (r.id)}
						<tr>
							{#each columns as c (c.key)}
								{const v = $derived(r.original[c.key])}
								<td class={{ num: isNumeric(c), wide: c.wide, long: c.wide && typeof v === 'string' && v.length > LONG, date: c.format === 'date', missing: whyMissing(r.original, c) }} title={c.format === 'cad_compact' ? fmt.cadFull(v as number) : undefined}>
									{#if c.custom && cell}
										{@render cell(r.original, c)}
									{:else if c.format === 'level' && v}
										<LevelTag level={v as Level} />
									{:else if c.format === 'link'}
										{#if safe(v)}<a href={v as string} rel="external noopener">View record</a>{:else}{fmt.NO_VALUE}{/if}
									{:else}
										{text(r.original, c)}
									{/if}
								</td>
							{/each}
						</tr>
					{:else}
						<tr><td class="none" colspan={columns.length}>{search ? `No rows match “${search}”.` : 'No rows to show.'}</td></tr>
					{/each}
				</tbody>
			</table>
		</ScrollArea>

		<div class="foot">
			<span aria-live="polite">
				{matching.length ? `Rows ${count(from)} to ${count(to)} of ${count(matching.length)}` : 'No rows'}{#if totalRows && totalRows > rows.length}. This site holds the top {count(rows.length)} of {count(totalRows)} records.{/if}
			</span>
			{#if table.getPageCount() > 1}
				<span class="pager">
					<button class="btn" onclick={() => table.previousPage()} disabled={!table.getCanPreviousPage()}>Previous</button>
					<span>Page {paging.pageIndex + 1} of {table.getPageCount()}</span>
					<button class="btn" onclick={() => table.nextPage()} disabled={!table.getCanNextPage()}>Next</button>
				</span>
			{/if}
		</div>
		{#if sources?.length}<SourceFooter {sources} />{/if}
	</div>
{/if}

<style>
	.card {
		display: flex;
		flex-direction: column;
		gap: var(--s3);
		min-width: 0;
	}
	.framed {
		background: var(--surface);
		border: 1px solid var(--rule);
		border-radius: var(--radius);
		padding: var(--s5);
	}
	.tools,
	.foot,
	.pager {
		display: flex;
		flex-wrap: wrap;
		gap: var(--s3);
		align-items: center;
	}
	.tools,
	.foot {
		justify-content: space-between;
	}
	.foot {
		font-size: var(--text-xs);
		color: var(--ink-2);
	}
	.tools label {
		flex: 0 1 22rem;
	}
	input {
		width: 100%;
	}
	table {
		/* Not collapsed: borders would scroll away from headings that stay. */
		border-collapse: separate;
		border-spacing: 0;
		width: 100%;
		font-size: var(--text-sm);
		line-height: 1.4;
	}
	th {
		text-align: left;
		vertical-align: bottom;
		border-bottom: 1px solid var(--axis);
		padding: var(--s2) var(--s3);
		font-weight: 600;
		background: var(--surface);
		position: sticky;
		top: 0;
		z-index: 2;
	}
	/* What a row is about stays in view while its figures scroll by. */
	th:first-child,
	td:first-child {
		position: sticky;
		left: 0;
		background: var(--surface);
	}
	th:first-child {
		z-index: 3;
	}
	td:first-child {
		z-index: 1;
	}
	th button {
		all: unset;
		cursor: pointer;
		white-space: nowrap;
		display: inline-flex;
		align-items: center;
		min-height: var(--tap);
	}
	th button:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}
	.arrow {
		font-size: 0.6rem;
		margin-left: 0.3rem;
		opacity: 0;
	}
	th button:hover .arrow {
		opacity: 0.45;
	}
	.arrow.active {
		opacity: 1 !important;
	}
	td {
		border-bottom: 1px solid var(--rule);
		padding: var(--s2) var(--s3);
		vertical-align: top;
		min-width: 7rem;
	}
	td.missing {
		color: var(--ink-2);
		font-style: italic;
	}
	td.wide {
		min-width: 14rem;
	}
	td.long {
		min-width: 30rem;
	}
	.date {
		white-space: nowrap;
	}
	.num {
		text-align: right;
		font-variant-numeric: tabular-nums;
		white-space: nowrap;
	}
	tbody tr:hover,
	tbody tr:hover td:first-child {
		background: var(--surface-2);
	}
	.none {
		text-align: center;
		color: var(--ink-2);
		padding: var(--s6);
	}
	@media (max-width: 40rem) {
		.framed {
			padding: var(--s4);
		}
		td:first-child {
			min-width: 6.5rem;
			max-width: 10rem;
			overflow-wrap: anywhere;
		}
		td.long {
			min-width: 20rem;
		}
		.tools label {
			flex: 1 1 100%;
		}
	}
</style>
