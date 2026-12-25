<!--
	A long table folded behind one line. Every record list on the site uses this. Its rows come
	with the page (`data`), or from a file of their own fetched when it is opened (`remote`).
-->
<script lang="ts" generics="Row extends object">
	import type { Snippet } from 'svelte';
	import type { TableData } from '#lib/data/types.ts';
	import BesideNotes from './BesideNotes.svelte';
	import DataTable, { type Column } from './DataTable.svelte';
	import EmptyState from './EmptyState.svelte';

	interface Props {
		/** Names the records, e.g. "Contracts". Also the table's caption and CSV file name. */
		title: string;
		data?: TableData<Row> | null;
		/** A list in its own file (see `loadFile`); `count` is the number of rows in it. */
		remote?: { count: number; load: () => Promise<TableData<Row> | string> };
		/** Rows to show when a filter applies; otherwise data.rows. */
		rows?: Row[];
		columns: Column<Row>[];
		searchLabel?: string;
		cell?: Snippet<[Row, Column<Row>]>;
	}
	let { title, data, remote, rows, columns, searchLabel, cell }: Props = $props();
	const count = $derived(remote?.count ?? (rows ?? data?.rows ?? []).length);
	let open = $state(false);
</script>

{#snippet records(list: TableData<Row>)}
	<BesideNotes block={list} />
	<!-- Without a filter, the total says how many records were left out of the file. -->
	<DataTable caption={title} {columns} rows={rows ?? list.rows} totalRows={rows ? undefined : list.total_rows} sources={list.sources} {searchLabel} {cell} />
{/snippet}

<details bind:open>
	<summary>
		<strong>{title}</strong>
		<span>{data || remote ? `Browse ${count.toLocaleString('en-CA')} ${count === 1 ? 'record' : 'records'}` : 'Not loaded yet'}</span>
	</summary>
	{#if remote}
		{#if open}
			{#await remote.load()}
				<p role="status">Loading the list…</p>
			{:then list}
				{#if typeof list === 'string'}<p role="alert">The list did not load: {list}. Try reloading the page.</p>{:else}{@render records(list)}{/if}
			{/await}
		{/if}
	{:else if !data}
		<EmptyState kind="missing" />
	{:else if open}
		{@render records(data)}
	{/if}
</details>

<style>
	details {
		background: var(--surface);
		border: 1px solid var(--rule);
		border-radius: var(--radius);
		min-width: 0;
	}
	summary {
		cursor: pointer;
		padding: var(--s3) var(--s4);
	}
	summary:hover strong {
		text-decoration: underline;
	}
	summary span {
		color: var(--ink-2);
		font-size: var(--text-sm);
		margin-left: var(--s2);
	}
	details > :global(:not(summary)) {
		margin: 0 var(--s4) var(--s4);
	}
</style>
