<!-- Shared frame: title, description, controls, empty state, table view, source footer. -->
<script lang="ts" generics="Row extends object">
	import type { Snippet } from 'svelte';
	import DataTable, { type Column } from '#lib/components/DataTable.svelte';
	import EmptyState from '#lib/components/EmptyState.svelte';
	import SourceFooter from '#lib/components/SourceFooter.svelte';
	import type { SourceRef } from '#lib/data/types.ts';

	interface Props {
		title: string;
		/** What the chart shows and how to read it. */
		description: string;
		sources: SourceRef[] | undefined;
		/** 'missing': block is null. 'empty': loaded, but nothing to show. */
		state: 'ready' | 'missing' | 'empty';
		/** The same figures as a table, for screen readers and checking. */
		table?: { columns: Column<Row>[]; rows: Row[] };
		controls?: Snippet;
		children: Snippet;
	}
	let { title, description, sources, state: status, table, controls, children }: Props = $props();

	const id = $props.id();
	let showTable = $state(false);
</script>

<figure aria-labelledby="{id}-t" aria-describedby="{id}-d">
	<header>
		<div>
			<h3 id="{id}-t">{title}</h3>
			<p id="{id}-d">{description}</p>
		</div>
		{#if table && status === 'ready'}
			<button class="btn" onclick={() => (showTable = !showTable)}>{showTable ? 'Show chart' : 'Show table'}</button>
		{/if}
	</header>

	{#if status !== 'ready'}
		<EmptyState kind={status} />
	{:else}
		{#if controls}<div class="controls">{@render controls()}</div>{/if}
		{#if showTable && table}
			<DataTable columns={table.columns} rows={table.rows} caption={title} pageSize={15} />
		{:else}
			{@render children()}
		{/if}
	{/if}

	{#if sources?.length}<SourceFooter {sources} />{/if}
</figure>

<style>
	figure {
		background: var(--surface);
		border: 1px solid var(--rule);
		border-radius: var(--radius);
		padding: var(--s5);
		display: flex;
		flex-direction: column;
		gap: var(--s4);
		min-width: 0;
	}
	header {
		display: flex;
		justify-content: space-between;
		align-items: flex-start;
		flex-wrap: wrap;
		gap: var(--s3) var(--s4);
	}
	header > div {
		flex: 1 1 17rem;
	}
	header .btn {
		flex-shrink: 0;
	}
	.controls:empty {
		display: none;
	}
	header p {
		color: var(--ink-2);
		font-size: var(--text-sm);
		margin-top: var(--s1);
		max-width: 65ch;
	}
	.controls {
		display: flex;
		flex-wrap: wrap;
		gap: var(--s2) var(--s4);
		align-items: center;
	}
	@media (max-width: 40rem) {
		figure {
			padding: var(--s4);
		}
	}
</style>
