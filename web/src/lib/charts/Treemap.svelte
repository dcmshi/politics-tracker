<script lang="ts">
	import type { Column } from '#lib/components/DataTable.svelte';
	import type { TreemapData } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import { inkOn, seriesColor } from '#lib/design/palette.ts';
	import type { ChartTheme } from '#lib/design/theme.svelte.ts';
	import Chart from './Chart.svelte';
	import ChartFrame from './ChartFrame.svelte';
	import { tipRow, tipTitle, tooltip } from './options.ts';

	interface Props {
		title: string;
		description: string;
		data: TreemapData | null | undefined;
		height?: number;
	}
	let { title, description, data, height = 420 }: Props = $props();

	const word = $derived(data?.measure === 'budget' ? 'Approved budget' : 'Spending');
	const total = $derived((data?.nodes ?? []).reduce((a, n) => a + n.value, 0));
	const rows = $derived(
		(data?.nodes ?? []).flatMap((n) => [
			{ name: n.label, part: 'All programs', value: n.value, share: total ? n.value / total : null },
			...n.children.map((c) => ({ name: n.label, part: c.label, value: c.value, share: total ? c.value / total : null }))
		])
	);
	type Row = (typeof rows)[number];

	const option = $derived((t: ChartTheme, narrow: boolean) => {
		// Boxes too small for readable text go unlabelled; the tooltip and table name them.
		const big = (v: number) => v / total > (narrow ? 0.05 : 0.015);
		return {
		textStyle: { fontFamily: t.font },
		tooltip: {
			...tooltip(t),
			formatter: (p: { treePathInfo: { name: string }[]; value: number }) =>
				tipTitle(p.treePathInfo.slice(1).map((x) => x.name).join(' / ')) +
				tipRow(word, fmt.cadFull(p.value)) +
				tipRow('Share of total', fmt.percent(p.value / total))
		},
		series: [
			{
				type: 'treemap' as const,
				roam: false,
				nodeClick: false as const,
				breadcrumb: { show: false },
				left: 0,
				right: 0,
				top: 0,
				bottom: 0,
				itemStyle: { borderColor: t.surface, borderWidth: 0, gapWidth: 2 },
				levels: [
					{ itemStyle: { gapWidth: 4 } },
					{ itemStyle: { gapWidth: 1 }, upperLabel: { show: true, height: 24 } }
				],
				data: data!.nodes.map((n) => {
					const color = seriesColor(t, n.sector ?? 'other', 99);
					const ink = inkOn(color);
					const label = { color: ink, fontFamily: t.font, fontSize: 12, overflow: 'truncate' as const };
					return {
						name: n.label,
						value: n.value,
						itemStyle: { color, borderColor: color },
						label: { ...label, formatter: `{b}\n${fmt.cadCompact(n.value)}`, lineHeight: 16 },
						upperLabel: { ...label, show: true, fontWeight: 650, formatter: big(n.value / 2) ? `{b}  ${fmt.cadCompact(n.value)}` : ' ' },
						children: n.children.map((c) => ({
							name: c.label,
							value: c.value,
							itemStyle: { color, borderColor: t.surface },
							label: { ...label, formatter: `{b}\n${fmt.cadCompact(c.value)}`, lineHeight: 16, show: big(c.value) }
						}))
					};
				})
			}
		]
	};
	});

	const columns: Column<Row>[] = $derived([
		{ key: 'name', label: 'Name' },
		{ key: 'part', label: 'Program' },
		{ key: 'value', label: word, format: 'cad' },
		{ key: 'share', label: 'Share of total', format: 'percent' }
	]);
</script>

<ChartFrame
	{title}
	description="{description}{data ? ` ${word}, ${data.fiscal_year}.` : ''}"
	sources={data?.sources}
	state={!data ? 'missing' : rows.length ? 'ready' : 'empty'}
	table={{ columns, rows }}
>
	<Chart {option} {height} label="Treemap: {title}. {description}" />
</ChartFrame>
