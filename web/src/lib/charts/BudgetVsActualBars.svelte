<script lang="ts">
	import type { Column } from '#lib/components/DataTable.svelte';
	import type { BudgetActualData } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import type { ChartTheme } from '#lib/design/theme.svelte.ts';
	import Chart from './Chart.svelte';
	import ChartFrame from './ChartFrame.svelte';
	import { axisLabel, legend, tipRow, tipTitle, tooltip, valueAxis } from './options.ts';

	interface Props {
		title: string;
		description: string;
		data: BudgetActualData | null | undefined;
	}
	let { title, description, data }: Props = $props();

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
		legend: { ...legend(t), data: ['Actual', { name: 'Budget', icon: 'rect', itemStyle: { color: t.ink } }] },
		grid: { top: 36, right: 64, bottom: 8, left: 4, outerBoundsMode: 'same' as const, outerBoundsContain: 'axisLabel' as const },
		tooltip: {
			...tooltip(t),
			trigger: 'axis' as const,
			axisPointer: { type: 'shadow' as const, shadowStyle: { color: t.ink, opacity: 0.05 } },
			formatter: (items: { dataIndex: number }[]) => {
				const r = rows[items[0].dataIndex];
				return (
					tipTitle(r.label) +
					tipRow('Budget', fmt.cadFull(r.budget)) +
					tipRow('Actual', fmt.cadFull(r.actual)) +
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
				name: 'Actual',
				type: 'bar' as const,
				data: rows.map((r) => r.actual),
				color: t.cat[0],
				barWidth: 14,
				itemStyle: { borderRadius: [0, 4, 4, 0] }
			},
			{
				name: 'Budget',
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

	const columns: Column<Row>[] = [
		{ key: 'label', label: 'Name' },
		{ key: 'budget', label: 'Budget', format: 'cad' },
		{ key: 'actual', label: 'Actual', format: 'cad' },
		{ key: 'difference', label: 'Difference', format: 'cad' },
		{ key: 'variance', label: 'Difference, %', format: 'percent' }
	];
</script>

<ChartFrame
	{title}
	description="{description}{data ? ` Fiscal year ${data.fiscal_year}.` : ''}"
	sources={data?.sources}
	state={!data ? 'missing' : rows.length ? 'ready' : 'empty'}
	table={{ columns, rows }}
>
	<Chart {option} height={rows.length * 40 + 70} label="Bar chart comparing budget with actual spending: {title}. {description}" />
</ChartFrame>
