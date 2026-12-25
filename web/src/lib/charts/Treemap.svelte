<!-- Organizations and their programs in one year: ranked bars to compare them, or boxes to see how they fill the whole. -->
<script lang="ts">
	import type { Column } from '#lib/components/DataTable.svelte';
	import Segmented from '#lib/components/Segmented.svelte';
	import { SECTOR_LABEL } from '#lib/data/sectors.ts';
	import type { TreemapData } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import { inkOn, NEUTRAL_KEYS, seriesColor, seriesCssColor } from '#lib/design/palette.ts';
	import type { ChartTheme } from '#lib/design/theme.svelte.ts';
	import Chart from './Chart.svelte';
	import ChartFrame from './ChartFrame.svelte';
	import Legend from './Legend.svelte';
	import Bars from './marks/Bars.svelte';
	import { altText, tipRow, tipTitle, tooltip } from './options.ts';

	interface Props {
		title: string;
		description: string;
		data: TreemapData | null | undefined;
		height?: number;
	}
	let { title, description, data, height = 420 }: Props = $props();

	/** Lengths are compared more exactly than areas, and most boxes are too small to name: open on bars. */
	let view = $state<'bars' | 'boxes'>('bars');
	const SHOWN = 12;

	/** The page describes the boxes. */
	const reads = $derived(view === 'boxes' ? description : 'Largest first. The second line gives each one\u2019s part of the whole and its largest program.');

	const word = $derived(data?.measure === 'budget' ? 'Approved budget' : 'Spending');
	/** Sectors in the picture, for the colour key. */
	const sectors = $derived.by(() => {
		const used = new Set((data?.nodes ?? []).flatMap((n) => (n.children.length ? n.children : [n]).map((x) => x.sector)));
		const present = (Object.keys(SECTOR_LABEL) as (keyof typeof SECTOR_LABEL)[]).filter((s) => used.has(s));
		const grey = present.filter((s) => NEUTRAL_KEYS.has(s));
		return [
			...present.filter((s) => !NEUTRAL_KEYS.has(s)).map((s) => ({ key: s as string, label: SECTOR_LABEL[s], color: seriesCssColor(s) })),
			...(grey.length ? [{ key: 'other', label: grey.map((s) => SECTOR_LABEL[s]).join(' or '), color: seriesCssColor('other') }] : [])
		];
	});
	const total = $derived((data?.nodes ?? []).reduce((a, n) => a + n.value, 0));
	const rows = $derived(
		(data?.nodes ?? []).flatMap((n) => [
			{ name: n.label, part: 'All programs', value: n.value, share: total ? n.value / total : null },
			...n.children.map((c) => ({ name: n.label, part: c.label, value: c.value, share: total ? c.value / total : null }))
		])
	);
	type Row = (typeof rows)[number];

	/** e.g. "31% of the total · largest program: Canada Health Transfer, $54.7B". */
	const about = (n: TreemapData['nodes'][number]) => {
		const first = n.children.filter((c) => !/^other programs$/i.test(c.label)).sort((a, b) => b.value - a.value)[0];
		const share = total ? `${fmt.percent(n.value / total, n.value / total < 0.01 ? 1 : 0)} of the total` : '';
		return first && first.label !== n.label ? `${share} \u00b7 largest program: ${first.label}, ${fmt.cadCompact(first.value)}` : share;
	};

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
					// Money inside one organization can serve several sectors, so each program has
					// its own colour and the organization around them is a neutral frame.
					const color = n.children.length ? t.colors['pair-1'] : seriesColor(t, n.sector ?? 'other');
					const label = { color: inkOn(color), fontFamily: t.font, fontSize: 12, overflow: 'truncate' as const };
					return {
						name: n.label,
						value: n.value,
						itemStyle: { color, borderColor: color },
						label: { ...label, formatter: `{b}\n${fmt.cadCompact(n.value)}`, lineHeight: 16 },
						upperLabel: { ...label, show: true, fontWeight: 650, formatter: big(n.value / 2) ? `{b}  ${fmt.cadCompact(n.value)}` : ' ' },
						children: n.children.map((c) => {
							const own = seriesColor(t, c.sector ?? 'other');
							return {
								name: c.label,
								value: c.value,
								itemStyle: { color: own, borderColor: t.surface },
								label: { ...label, color: inkOn(own), formatter: `{b}\n${fmt.cadCompact(c.value)}`, lineHeight: 16, show: big(c.value) }
							};
						})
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
	description="{reads}{data ? ` ${word}, ${data.fiscal_year}.` : ''}"
	block={data}
	empty={!rows.length}
	table={{ columns, rows }}
>
	{#snippet controls()}
		<Segmented
			legend="View"
			bind:value={view}
			options={[
				{ value: 'bars', label: 'Largest first' },
				{ value: 'boxes', label: 'Boxes, with programs' }
			]}
		/>
	{/snippet}
	{#if view === 'bars'}
		<Bars limit={SHOWN} bars={(data?.nodes ?? []).map((n) => ({ label: n.label, note: about(n), value: n.value, text: fmt.cadCompact(n.value) }))} />
	{:else}
		<Legend items={sectors} />
		<Chart {option} {height} label={altText('Treemap', title, data, description)} />
	{/if}
</ChartFrame>
