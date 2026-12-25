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
	import Fold from './Fold.svelte';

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
</script>

{#snippet records(list: TableData<Row>)}
	<BesideNotes block={list} />
	<!-- Without a filter, the total says how many records were left out of the file. -->
	<DataTable caption={title} {columns} rows={rows ?? list.rows} totalRows={rows ? undefined : list.total_rows} sources={list.sources} {searchLabel} {cell} />
{/snippet}

<Fold {title} kind={remote ? 'file' : 'records'} hint={data || remote ? `Browse ${count.toLocaleString('en-CA')} ${count === 1 ? 'record' : 'records'}` : 'Not loaded yet'}>
	{#if remote}
		{#await remote.load()}
			<p role="status">Loading the list…</p>
		{:then list}
			{#if typeof list === 'string'}<p role="alert">The list did not load: {list}. Try reloading the page.</p>{:else}{@render records(list)}{/if}
		{/await}
	{:else if !data}
		<EmptyState kind="missing" />
	{:else}
		{@render records(data)}
	{/if}
</Fold>
