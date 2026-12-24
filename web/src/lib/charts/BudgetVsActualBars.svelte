<script lang="ts">
	import type { Column } from '#lib/components/DataTable.svelte';
	import type { BudgetActualData } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import type { ChartTheme } from '#lib/design/theme.svelte.ts';
	import Chart from './Chart.svelte';
	import ChartFrame from './ChartFrame.svelte';
	import { altText, axisLabel, legend, tipRow, tipTitle, tooltip, valueAxis } from './options.ts';

	interface Props {
		title: string;
		data: BudgetActualData | null | undefined;
	}
	let { title, data }: Props = $props();

	const budgetLabel = $derived(data?.budget_label ?? 'Budget');
	const topic = $derived(data?.scope ? `${data.scope}: ${title.charAt(0).toLowerCase()}${title.slice(1)}` : title);
	const about = $derived(
		`Bars show what was spent${data ? ` in ${data.fiscal_year}` : ''}; the dark tick shows the amount ${budgetLabel.charAt(0).toLowerCase()}${budgetLabel.slice(1)}. The percentage is how far spending landed from it.`
	);
	const rows = $derived(
		(data?.rows ?? []).map((r) => ({
			...r,
			difference: r.actual - r.budget,
			variance: r.budget ? (r.actual - r.budget) / r.budget : null
		}))
	);
	type Row = (typeof rows)[number];

	const option = $derived((t: ChartTheme, narrow: boolean) => ({
		textStyle: { fontFamily: t.font },
		legend: { ...legend(t), data: ['Spent', { name: budgetLabel, icon: 'rect', itemStyle: { color: t.ink } }] },
		grid: { top: 36, right: 64, bottom: 8, left: 4, outerBoundsMode: 'same' as const, outerBoundsContain: 'axisLabel' as const },
		tooltip: {
			...tooltip(t),
			trigger: 'axis' as const,
			axisPointer: { type: 'shadow' as const, shadowStyle: { color: t.ink, opacity: 0.05 } },
			formatter: (items: { dataIndex: number }[]) => {
				const r = rows[items[0].dataIndex];
				return (
					tipTitle(r.label) +
					tipRow(budgetLabel, fmt.cadFull(r.budget)) +
					tipRow('Spent', fmt.cadFull(r.actual)) +
					tipRow('Difference', `${fmt.cadCompact(r.difference)} (${fmt.percentChange(r.variance)})`)
				);
			}
		},
		xAxis: { ...valueAxis(t, fmt.cadCompact), splitNumber: narrow ? 2 : 4 },
		yAxis: {
			type: 'category' as const,
			inverse: true,
			data: rows.map((r) => r.label),
			axisLabel: { ...axisLabel(t), color: t.ink, fontSize: 13, width: narrow ? 104 : 200, overflow: 'break' as const, lineHeight: 15 },
			axisLine: { lineStyle: { color: t.axis } },
			axisTick: { show: false }
		},
		series: [
			{
				name: 'Spent',
				type: 'bar' as const,
				data: rows.map((r) => r.actual),
				color: t.colors.mark,
				barWidth: 14,
				itemStyle: { borderRadius: [0, 4, 4, 0] }
			},
			{
				name: budgetLabel,
				type: 'scatter' as const,
				symbol: 'rect',
				symbolSize: [3, 26],
				data: rows.map((r) => r.budget),
				itemStyle: { color: t.ink, opacity: 1 },
				label: {
					show: true,
					position: 'right' as const,
					distance: 8,
					color: t.ink2,
					fontFamily: t.font,
					fontSize: 12,
					backgroundColor: t.surface,
					padding: [1, 3],
					formatter: (p: { dataIndex: number }) => fmt.percentChange(rows[p.dataIndex].variance)
				},
				z: 3
			}
		]
	}));

	const columns: Column<Row>[] = $derived([
		{ key: 'label', label: 'Name' },
		{ key: 'budget', label: budgetLabel, format: 'cad' },
		{ key: 'actual', label: 'Spent', format: 'cad' },
		{ key: 'difference', label: 'Difference', format: 'cad' },
		{ key: 'variance', label: 'Difference, %', format: 'percent' }
	]);
</script>

<ChartFrame
	title={topic}
	description={about}
	block={data}
	empty={!rows.length}
	table={{ columns, rows }}
>
	<Chart {option} height={rows.length * 40 + 70} label={altText('Bar chart', topic, data, about)} />
</ChartFrame>
