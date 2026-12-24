<!-- The twelve months of each kind of record, with the last month of the fiscal year picked out and an even month as reference. -->
<script lang="ts">
	import type { Column } from '#lib/components/DataTable.svelte';
	import type { YearEndData } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import ChartFrame from './ChartFrame.svelte';
	import Columns from './marks/Columns.svelte';

	let { title, description, data }: { title: string; description: string; data: YearEndData | null | undefined } = $props();
	const panels = $derived(data?.panels ?? []);
	const max = $derived(Math.max(0, ...panels.flatMap((p) => p.months.map((m) => m.share))));
	const measure = { count: 'by number', value: 'by dollars: the source gives no number of purchases' };
	const rows = $derived(panels.flatMap((p) => p.months.map((m) => ({ label: fmt.capitalize(p.label), month_name: m.month_name, share: m.share }))));
	const columns: Column<(typeof rows)[number]>[] = [
		{ key: 'label', label: 'Records' },
		{ key: 'month_name', label: 'Month' },
		{ key: 'share', label: 'Share of the year', format: 'percent' }
	];
</script>

<ChartFrame {title} {description} block={data} empty={!panels.length} table={{ columns, rows }}>
	<div class="panels">
		{#each panels as p (p.label)}
			{const last = $derived(p.months[p.months.length - 1])}
			<div>
				<h4>{fmt.capitalize(p.label)}</h4>
				<p>{p.period_label}, {measure[p.measure]}</p>
				<Columns
					height={150}
					{max}
					format={(v) => fmt.percent(v, 0)}
					label="{fmt.capitalize(p.label)} by month. {last.month_name}, the last month of the fiscal year, holds {fmt.percent(last.share)}; an even month would hold {fmt.percent(data!.even_share)}."
					guides={[{ value: data!.even_share, label: `Even month ${fmt.percent(data!.even_share)}` }]}
					columns={p.months.map((m) => ({
						key: m.month_name,
						value: m.share,
						tick: m.month_name.slice(0, 1),
						tip: `${m.month_name}: ${fmt.percent(m.share)}`,
						tone: m === last ? 'mark' : 'plain',
						label: m === last ? fmt.percent(m.share) : undefined
					}))}
				/>
			</div>
		{/each}
	</div>
</ChartFrame>

<style>
	.panels {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(min(17rem, 100%), 1fr));
		gap: var(--s5);
	}
	h4 {
		margin: 0;
		font-size: var(--text-sm);
	}
	p {
		font-size: var(--text-xs);
		color: var(--ink-2);
	}
</style>
