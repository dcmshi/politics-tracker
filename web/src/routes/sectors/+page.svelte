<script lang="ts">
	import LinePanels from '#lib/charts/LinePanels.svelte';
	import SectorDots from '#lib/charts/SectorDots.svelte';
	import TimeSeriesChart from '#lib/charts/TimeSeriesChart.svelte';
	import PageShell from '#lib/components/PageShell.svelte';
	import Section from '#lib/components/Section.svelte';
	import Segmented from '#lib/components/Segmented.svelte';
	import { LEVELS, LEVEL_KEYS } from '#lib/data/levels.ts';
	import { sectorsOf } from '#lib/data/sectors.ts';
	import type { Level, SectorKey } from '#lib/data/types.ts';
	let { data } = $props();

	const comparisons = $derived(data.result.data?.comparisons ?? []);
	const levels = $derived(LEVEL_KEYS.filter((l) => comparisons.some((c) => c.series.nominal.some((s) => s.key === l))));
	let level = $state<Level>(LEVEL_KEYS[0]);
	let sector = $state<SectorKey | ''>('');
	const one = $derived(comparisons.find((c) => c.sector === sector) ?? comparisons[0]);
</script>

<PageShell
	title="Sectors"
	intro="The same sectors compared across all three governments."
	result={data.result}
>
	{#snippet lead(d)}
		<SectorDots
			title="Spending by sector and government"
			description="Dollars per resident of each government in one year."
			data={d.by_government}
		/>
	{/snippet}
	{#snippet children(d)}
		<Section title="One government, sector by sector">
			<LinePanels
				title="{LEVELS[level].title}: spending in each sector"
				description="One sector at a time against the others."
				data={sectorsOf(level, comparisons, d.panel_headlines[level] ?? null)}
			>
				{#snippet controls()}
					{#if levels.length > 1}
						<Segmented legend="Government" bind:value={level} options={levels.map((l) => ({ value: l, label: LEVELS[l].label }))} />
					{/if}
				{/snippet}
			</LinePanels>
		</Section>
		<Section title="One sector, government by government">
			<TimeSeriesChart
				title={one?.label ?? 'Spending in one sector'}
				description="Spending by each government, by year. Per-person figures use each government’s own population."
				data={one?.series}
			>
				{#snippet controls()}
					<label>
						Sector
						<select class="btn" bind:value={() => one?.sector ?? '', (v) => (sector = v)}>
							{#each comparisons as c (c.sector)}<option value={c.sector}>{c.label}</option>{/each}
						</select>
					</label>
				{/snippet}
			</TimeSeriesChart>
		</Section>
	{/snippet}
</PageShell>

<style>
	label {
		font-size: var(--text-xs);
		font-weight: 550;
	}
</style>
