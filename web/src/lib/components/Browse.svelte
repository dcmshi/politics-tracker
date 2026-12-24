<!-- A long table folded behind one line. Every record list on the site uses this. -->
<script lang="ts" generics="Row extends object">
	import type { Snippet } from 'svelte';
	import type { TableData } from '#lib/data/types.ts';
	import BesideNotes from './BesideNotes.svelte';
	import DataTable, { type Column } from './DataTable.svelte';
	import EmptyState from './EmptyState.svelte';

	interface Props {
		/** Names the records, e.g. "Contracts". Also the table's caption and CSV file name. */
		title: string;
		data: TableData<Row> | null | undefined;
		/** Rows to show when a filter applies; otherwise data.rows. */
		rows?: Row[];
		columns: Column<Row>[];
		searchLabel?: string;
		cell?: Snippet<[Row, Column<Row>]>;
	}
	let { title, data, rows, columns, searchLabel, cell }: Props = $props();
	const shown = $derived(rows ?? data?.rows ?? []);
	let open = $state(false);
</script>

<details bind:open>
	<summary>
		<strong>{title}</strong>
		<span>{data ? `Browse ${shown.length.toLocaleString('en-CA')} ${shown.length === 1 ? 'record' : 'records'}` : 'Not loaded yet'}</span>
	</summary>
	{#if !data}
		<EmptyState kind="missing" />
	{:else if open}
		<BesideNotes block={data} />
		<!-- Without a filter, the total says how many records were left out of the file. -->
		<DataTable caption={title} {columns} rows={shown} totalRows={rows ? undefined : data.total_rows} sources={data.sources} {searchLabel} {cell} />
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
	summary span {
		color: var(--ink-2);
		font-size: var(--text-sm);
		margin-left: var(--s2);
	}
	details > :global(:not(summary)) {
		margin: 0 var(--s4) var(--s4);
	}
</style>
