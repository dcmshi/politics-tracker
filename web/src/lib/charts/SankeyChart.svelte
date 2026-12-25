<!-- Money in and out of one pot, from one government and one year. A narrow screen gets the same amounts as two lists of bars. -->
<script lang="ts">
	import type { Column } from '#lib/components/DataTable.svelte';
	import type { SankeyData } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import { seriesColor } from '#lib/design/palette.ts';
	import type { ChartTheme } from '#lib/design/theme.svelte.ts';
	import Chart from './Chart.svelte';
	import ChartFrame from './ChartFrame.svelte';
	import Bars from './marks/Bars.svelte';
	import { altText, tipRow, tipTitle, tooltip } from './options.ts';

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

	/** Bars until the page knows it is wide, so the figures are there before any script runs. */
	let wide = $state(false);
	$effect(() => {
		const query = matchMedia('(min-width: 72rem)');
		const set = () => (wide = query.matches);
		set();
		query.addEventListener('change', set);
		return () => query.removeEventListener('change', set);
	});
	/** Links into the pot, and links out of it. */
	const sides = $derived.by(() => {
		const links = data?.links ?? [];
		const pots = new Set(links.map((l) => l.target).filter((id) => links.some((l) => l.source === id)));
		const list = (key: 'source' | 'target', other: 'source' | 'target') =>
			links.filter((l) => pots.has(l[other])).map((l) => ({ label: names.get(l[key]) ?? l[key], value: l.value })).sort((a, b) => b.value - a.value);
		return [
			{ title: 'Money in', bars: list('source', 'target') },
			{ title: 'Money out', bars: list('target', 'source') }
		];
	});
	const largest = $derived(Math.max(0, ...sides.flatMap((s) => s.bars.map((b) => b.value))));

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
					itemStyle: { color: seriesColor(t, n.level ?? n.sector ?? 'other'), borderWidth: 0 }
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
	block={data}
	empty={!rows.length}
	table={{ columns, rows }}
>
	{#if wide}
	<Chart {option} {height} label={altText('Flow diagram', title, data, description)} />
	{:else}
		{#each sides as side (side.title)}
			<div>
				<h4>{side.title}</h4>
				<Bars max={largest} bars={side.bars.map((b) => ({ ...b, text: fmt.cadCompact(b.value) }))} />
			</div>
		{/each}
	{/if}
</ChartFrame>

<style>
	h4 {
		margin: 0 0 var(--s2);
		font-size: var(--text-sm);
	}
</style>
