<!--
	Around every chart: the finding as title, the topic below it, controls, cautions, a table
	of the same figures, and the source. `block` is the chart's data block as exported.
-->
<script lang="ts" generics="Row extends object">
	import type { Snippet } from 'svelte';
	import BesideNotes from '#lib/components/BesideNotes.svelte';
	import CountedAs from '#lib/components/CountedAs.svelte';
	import DataTable, { type Column } from '#lib/components/DataTable.svelte';
	import EmptyState from '#lib/components/EmptyState.svelte';
	import SourceFooter from '#lib/components/SourceFooter.svelte';
	import { usePage } from '#lib/data/page-context.ts';
	import type { Basis, Difference, SourceRef, Unit, Whole } from '#lib/data/types.ts';
	import { keepYears } from '#lib/design/format.ts';

	interface Props {
		/** The topic, e.g. "Total spending over time". The title when the data gives no headline. */
		title: string;
		/** What, where, when and in what unit; how to read it. */
		description: string;
		/** Null: not loaded yet. */
		block: { headline?: string | null; sources: SourceRef[]; wholes?: Whole[]; unit?: Unit } | null | undefined;
		/** Other figures for the same thing, for a block that is not a field of the page. */
		differences?: Difference[];
		/** How what is drawn is counted, when the block also names sources of something beside it. */
		bases?: (Basis | null)[];
		/** Loaded, but nothing to draw. */
		empty?: boolean;
		/** Replaces block.headline when a control on the chart changes the finding. */
		headline?: string | null;
		/** The same figures as a table, for screen readers and checking. */
		table?: { columns: Column<Row>[]; rows: Row[] };
		controls?: Snippet;
		children: Snippet;
	}
	let { title, description, block, differences, bases = block?.sources.map((s) => s.basis) ?? [], empty = false, headline = block?.headline, table, controls, children }: Props = $props();

	const id = $props.id();
	let showTable = $state(false);
	const status = $derived(!block ? 'missing' : empty ? 'empty' : 'ready');
	const page = usePage();
	/** The page's opening sentence is already on screen above its lead chart. */
	const finding = $derived(status === 'ready' && headline && headline !== page.answer() ? keepYears(headline) : null);
</script>

<figure aria-labelledby="{id}-t" aria-describedby="{id}-d">
	<header>
		<div>
			<h3 id="{id}-t">{finding ?? title}</h3>
			<p id="{id}-d">{#if finding}<strong>{title}.</strong>{' '}{/if}{keepYears(description)}</p>
			<!-- A chart that counts things has no dollars to explain. -->
			{#if block && status === 'ready' && block.unit !== 'count'}<CountedAs {bases} wholes={block.wholes} />{/if}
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
		<BesideNotes {block} {differences} />
	{/if}

	{#if block?.sources.length}<SourceFooter sources={block.sources} />{/if}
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
	.controls:not(:has(*)) {
		display: none;
	}
	header p {
		color: var(--ink-2);
		font-size: var(--text-sm);
		margin-top: var(--s1);
		max-width: 65ch;
	}
	header strong {
		font-weight: 600;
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
			gap: var(--s3);
		}
		h3 {
			font-size: var(--text-md);
		}
	}
</style>
