<!--
	How far each body's spending landed from what was planned or approved: one bar each side of a line at
	zero. Both amounts are printed under the name. Neutral colours: neither side is good or bad.
-->
<script lang="ts">
	import type { Column } from '#lib/components/DataTable.svelte';
	import Segmented from '#lib/components/Segmented.svelte';
	import type { BudgetActualData } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import ChartFrame from './ChartFrame.svelte';
	import Bars from './marks/Bars.svelte';

	interface Props {
		title: string;
		data: BudgetActualData | null | undefined;
	}
	let { title, data }: Props = $props();

	const budgetLabel = $derived(data?.budget_label ?? 'Budget');
	const lower = (text: string) => `${text.charAt(0).toLowerCase()}${text.slice(1)}`;
	const topic = $derived(data?.scope ? `${data.scope}: ${lower(title)}` : title);
	const about = $derived(
		`How far spending${data ? ` in ${data.fiscal_year}` : ''} landed from the amount ${lower(budgetLabel)}. Right of the line is more than that amount, left is less.`
	);
	let measure = $state<'difference' | 'variance'>('difference');
	const rows = $derived(
		(data?.rows ?? [])
			.map((r) => ({ ...r, difference: r.actual - r.budget, variance: r.budget ? (r.actual - r.budget) / r.budget : null }))
			.sort((a, b) => (b[measure] ?? 0) - (a[measure] ?? 0))
	);
	type Row = (typeof rows)[number];

	const columns: Column<Row>[] = $derived([
		{ key: 'label', label: 'Name' },
		{ key: 'budget', label: budgetLabel, format: 'cad' },
		{ key: 'actual', label: 'Spent', format: 'cad' },
		{ key: 'difference', label: 'Difference', format: 'cad' },
		{ key: 'variance', label: 'Difference, %', format: 'percent' }
	]);
	const signed = (v: number, text: string) => (v > 0 ? `+${text}` : text);
</script>

<ChartFrame title={topic} description={about} block={data} empty={!rows.length} table={{ columns, rows }}>
	{#snippet controls()}
		<Segmented
			legend="Difference shown"
			bind:value={measure}
			options={[
				{ value: 'difference', label: 'In dollars' },
				{ value: 'variance', label: 'In percent' }
			]}
		/>
	{/snippet}
	<Bars
		bars={rows
			.filter((r) => r[measure] !== null)
			.map((r) => ({
				label: r.label,
				note: `Spent ${fmt.cadCompact(r.actual)}; ${lower(budgetLabel)}: ${fmt.cadCompact(r.budget)}`,
				value: r[measure]!,
				text: signed(r[measure]!, measure === 'variance' ? fmt.percent(r.variance) : fmt.cadCompact(r.difference)),
				color: r.difference > 0 ? 'var(--mark)' : 'var(--pair-2)'
			}))}
	/>
</ChartFrame>
