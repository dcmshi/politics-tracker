<script lang="ts">
	import type { Column } from '#lib/components/DataTable.svelte';
	import type { SankeyData } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import { seriesColor } from '#lib/design/palette.ts';
	import type { ChartTheme } from '#lib/design/theme.svelte.ts';
	import Chart from './Chart.svelte';
	import ChartFrame from './ChartFrame.svelte';
	import { tipRow, tipTitle, tooltip } from './options.ts';

	interface Props {
		title: string;
		description: string;
		data: SankeyData | null | undefined;
		height?: number;
	}
	let { title, description, data, height = 480 }: Props = $props();

	const names = $derived(new Map((data?.nodes ?? []).map((n) => [n.id, n.label])));
	const rows = $derived(
		(data?.links ?? []).map((l) => ({
			source: names.get(l.source) ?? l.source,
			target: names.get(l.target) ?? l.target,
			value: l.value
		}))
	);
	type Row = (typeof rows)[number];

	const option = $derived((t: ChartTheme) => ({
		textStyle: { fontFamily: t.font },
		tooltip: {
			...tooltip(t),
			trigger: 'item' as const,
			formatter: (p: { dataType: string; name: string; value: number; data: { source: string; target: string } }) =>
				p.dataType === 'edge'
					? tipTitle(`${names.get(p.data.source)} to ${names.get(p.data.target)}`) + tipRow('Amount', fmt.cadFull(p.value))
					: tipTitle(names.get(p.name) ?? p.name) + tipRow('Total', fmt.cadFull(p.value))
		},
		series: [
			{
				type: 'sankey' as const,
				left: 4,
				right: 270,
				top: 8,
				bottom: 8,
				nodeWidth: 12,
				nodeGap: 14,
				draggable: false,
				emphasis: { focus: 'adjacency' as const },
				data: data!.nodes.map((n) => ({
					name: n.id,
					itemStyle: { color: seriesColor(t, n.level ?? n.sector ?? 'other', 99), borderWidth: 0 }
				})),
				links: data!.links,
				lineStyle: { color: 'source' as const, opacity: 0.28, curveness: 0.5 },
				label: {
					color: t.ink,
					fontFamily: t.font,
					fontSize: 13,
					formatter: (p: { name: string; value: number }) => `${names.get(p.name)}  ${fmt.cadCompact(p.value)}`
				}
			}
		]
	}));

	const columns: Column<Row>[] = [
		{ key: 'source', label: 'From' },
		{ key: 'target', label: 'To' },
		{ key: 'value', label: 'Amount', format: 'cad' }
	];
</script>

<ChartFrame
	{title}
	description="{description}{data ? ` Fiscal year ${data.fiscal_year}.` : ''}"
	sources={data?.sources}
	state={!data ? 'missing' : rows.length ? 'ready' : 'empty'}
	table={{ columns, rows }}
>
	<Chart {option} {height} minWidth={820} label="Flow diagram: {title}. {description}" />
</ChartFrame>
