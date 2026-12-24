<script lang="ts">
	import RankedBarChart from '#lib/charts/RankedBarChart.svelte';
	import TimeSeriesChart from '#lib/charts/TimeSeriesChart.svelte';
	import DataTable, { type Column } from '#lib/components/DataTable.svelte';
	import FlagBadge from '#lib/components/FlagBadge.svelte';
	import { FLAG_KINDS } from '#lib/components/flags.ts';
	import LevelFilter from '#lib/components/LevelFilter.svelte';
	import PageShell from '#lib/components/PageShell.svelte';
	import Section from '#lib/components/Section.svelte';
	import type { FlagKind, FlagRow, Level } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	let { data } = $props();

	let level = $state<Level | 'all'>('all');
	let kind = $state<FlagKind | 'all'>('all');
	const labels = Object.fromEntries(Object.entries(FLAG_KINDS).map(([k, v]) => [k, v.label]));

	const columns: Column<FlagRow>[] = [
		{ key: 'kind', label: 'Flag', custom: true, map: labels },
		{ key: 'level', label: 'Government', format: 'level' },
		{ key: 'organization', label: 'Organization', wide: true },
		{ key: 'subject', label: 'Subject' },
		{ key: 'period_label', label: 'Period' },
		{ key: 'explanation', label: 'What was measured', wide: true },
		{ key: 'metric_value', label: 'Measure', custom: true },
		{ key: 'amount', label: 'Amount', format: 'cad' },
		{ key: 'url', label: 'Record', format: 'link' }
	];
</script>

<PageShell
	title="Flags"
	intro="Patterns in the records that are worth a closer look. A flag is a prompt to ask questions, not proof of waste: many have an ordinary explanation."
	result={data.result}
>
	{#snippet children(d)}
		<Section title="Flagged records">
			{#snippet filters()}
				<LevelFilter bind:value={level} />
				<label>
					Flag type
					<select class="btn" bind:value={kind}>
						<option value="all">All types</option>
						{#each Object.entries(FLAG_KINDS) as [k, v] (k)}<option value={k}>{v.label}</option>{/each}
					</select>
				</label>
			{/snippet}
			<DataTable
				caption="Flagged records"
				{columns}
				rows={d.flags?.rows.filter((r) => (level === 'all' || r.level === level) && (kind === 'all' || r.kind === kind))}
				totalRows={d.flags?.total_rows}
				sources={d.flags?.sources}
				searchLabel="Search organization or subject"
			>
				{#snippet cell(row, column)}
					{#if column.key === 'kind'}
						<FlagBadge kind={row.kind} />
					{:else}
						{fmt.byUnit(row.metric_value, row.metric_unit, true)}
						{#if row.threshold !== null}<br /><small>flagged at {fmt.byUnit(row.threshold, row.metric_unit, true)}</small>{/if}
					{/if}
				{/snippet}
			</DataTable>
		</Section>

		<Section title="Patterns" columns>
			<RankedBarChart
				title="Flags by type"
				description="A higher count can simply mean more records are published."
				data={d.counts_by_kind}
			/>
			<RankedBarChart
				title="Share of contract value awarded without competition"
				description="By organization."
				data={d.sole_source_by_organization}
			/>
		</Section>
		<TimeSeriesChart
			title="Contract value signed each month"
			description="Jumps in March (federal and Ontario) or December (Toronto) can point to year-end spending."
			data={d.monthly_contract_value}
		/>

		<Section title="What each flag means">
			<dl>
				{#each Object.values(FLAG_KINDS) as k (k.label)}
					<div>
						<dt>{k.label}</dt>
						<dd>{k.measures}</dd>
						<dd class="benign">Possible ordinary reason: {k.benign}</dd>
					</div>
				{/each}
			</dl>
		</Section>
	{/snippet}
</PageShell>

<style>
	label {
		font-size: var(--text-xs);
		font-weight: 550;
	}
	select {
		margin-left: var(--s2);
	}
	small {
		color: var(--ink-2);
	}
	dl {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(min(20rem, 100%), 1fr));
		gap: var(--s4) var(--s5);
		font-size: var(--text-sm);
	}
	dt {
		font-weight: 650;
	}
	.benign {
		color: var(--ink-2);
	}
</style>
