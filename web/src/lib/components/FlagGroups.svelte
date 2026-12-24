<!--
	Flagged records, one card per rule: what is measured, the threshold, the ordinary reason,
	then the records folded away. The order comes from the data and never from the counts.
-->
<script lang="ts">
	import { filterRows, levelsIn } from '#lib/data/levels.ts';
	import type { FlagGroup, FlagRow, Level, TableData } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import Browse from './Browse.svelte';
	import type { Column } from './DataTable.svelte';
	import EmptyState from './EmptyState.svelte';
	import FlagBadge from './FlagBadge.svelte';
	import { FLAG_KINDS } from './flags.ts';
	import LevelFilter from './LevelFilter.svelte';

	let { groups, flags }: { groups: FlagGroup[] | null; flags: TableData<FlagRow> | null } = $props();
	let level = $state<Level | 'all'>('all');
	const rows = $derived(filterRows(flags?.rows, level) ?? flags?.rows ?? []);

	const columns: Column<FlagRow>[] = [
		{ key: 'organization', label: 'Organization', wide: true },
		{ key: 'level', label: 'Government', format: 'level' },
		{ key: 'subject', label: 'Subject', wide: true },
		{ key: 'period_label', label: 'Period' },
		{ key: 'explanation', label: 'What was measured', wide: true },
		{ key: 'metric_value', label: 'Measure', custom: true },
		{ key: 'amount', label: 'Amount', format: 'cad' },
		{ key: 'url', label: 'Record', format: 'link' }
	];
</script>

{#if !groups || !flags}
	<EmptyState kind="missing" />
{:else}
	<LevelFilter bind:value={level} levels={levelsIn(flags.rows)} />
	{#each groups as g (g.kind)}
		<article>
			<h3><FlagBadge kind={g.kind} /></h3>
			<p>{FLAG_KINDS[g.kind].measures} {g.rule}</p>
			<p><strong>Ordinary reason:</strong> {FLAG_KINDS[g.kind].benign}</p>
			<Browse
				title={FLAG_KINDS[g.kind].label}
				data={flags}
				rows={rows.filter((r) => r.kind === g.kind)}
				{columns}
				searchLabel="Search organization or subject"
			>
				{#snippet cell(row)}
					{fmt.byUnit(row.metric_value, row.metric_unit, true)}
					{#if row.threshold !== null}<br /><small>flagged at {fmt.byUnit(row.threshold, row.metric_unit, true)}</small>{/if}
				{/snippet}
			</Browse>
		</article>
	{/each}
{/if}

<style>
	article {
		background: var(--surface);
		border: 1px solid var(--rule);
		border-radius: var(--radius);
		padding: var(--s4);
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		gap: var(--s2);
		font-size: var(--text-sm);
	}
	p {
		max-width: 75ch;
	}
	small {
		color: var(--ink-2);
	}
</style>
