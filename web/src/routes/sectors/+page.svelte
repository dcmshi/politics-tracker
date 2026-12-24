<script lang="ts">
	import TimeSeriesChart from '#lib/charts/TimeSeriesChart.svelte';
	import DataTable, { type Column } from '#lib/components/DataTable.svelte';
	import EmptyState from '#lib/components/EmptyState.svelte';
	import PageShell from '#lib/components/PageShell.svelte';
	import Section from '#lib/components/Section.svelte';
	import type { SectorLevelRow } from '#lib/data/types.ts';
	let { data } = $props();

	const columns: Column<SectorLevelRow>[] = [
		{ key: 'label', label: 'Sector' },
		{ key: 'federal', label: 'Federal', format: 'cad_compact' },
		{ key: 'ontario', label: 'Ontario', format: 'cad_compact' },
		{ key: 'toronto', label: 'Toronto', format: 'cad_compact' },
		{ key: 'federal_per_capita', label: 'Federal, per person', format: 'cad' },
		{ key: 'ontario_per_capita', label: 'Ontario, per person', format: 'cad' },
		{ key: 'toronto_per_capita', label: 'Toronto, per person', format: 'cad' }
	];
</script>

<PageShell
	title="Sectors"
	intro="The same sectors compared across all three governments. Do not add the three together: a federal health transfer appears again when Ontario spends it. All figures are actual spending."
	result={data.result}
>
	{#snippet children(d)}
		<DataTable
			caption="Spending by sector and government, {d.period_label}"
			{columns}
			rows={d.table?.rows}
			totalRows={d.table?.total_rows}
			sources={d.table?.sources}
			searchLabel="Search sectors"
		/>
		<Section title="Sector by sector" intro="Per-person figures use each government’s own population." columns>
			{#if d.comparisons}
				{#each d.comparisons as c (c.sector)}
					<TimeSeriesChart
						title={c.label}
						description="{c.label} spending by each government, by year."
						data={c.series}
						height={280}
					/>
				{/each}
			{:else}
				<EmptyState kind="missing" />
			{/if}
		</Section>
	{/snippet}
</PageShell>
