<!-- Several measures of one thing, one above the other on the same time axis and the same vertical scale. Never two scales in one plot. -->
<script lang="ts">
	import type { TimeSeriesData } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import { seriesCssColor } from '#lib/design/palette.ts';
	import Cited from '#lib/components/Cited.svelte';
	import ChartFrame from './ChartFrame.svelte';
	import { countingNotes, cutsFor, segments } from './breaks.ts';
	import LinePanel from './marks/LinePanel.svelte';
	import { altText } from './options.ts';
	import { linear } from './scale.ts';

	interface Props {
		title: string;
		description: string;
		/** The first panel's finding heads the chart. Blocks share dates and series. */
		panels: { label: string; data: TimeSeriesData | null | undefined }[];
	}
	let { title, description, panels }: Props = $props();
	const ready = $derived(panels.flatMap((p) => (p.data ? [{ label: p.label, data: p.data }] : [])));
	const points = $derived(ready.flatMap((p) => p.data.nominal.flatMap((s) => s.points)));
	const dates = $derived(points.map((p) => p[0]).sort());
	let at = $state<string | null>(null);
	const y = $derived(linear(0, Math.max(0, ...points.map((p) => p[1] ?? 0))));
	const rows = $derived(
		ready.flatMap((p) => p.data.nominal.flatMap((s) => s.points.map(([date, value]) => ({ measure: p.label, series: s.label, date, period: fmt.period(date, p.data.grain), value }))))
	);
	const columns = $derived([
		{ key: 'measure' as const, label: 'Measure' },
		{ key: 'series' as const, label: 'Series' },
		{ key: 'period' as const, label: 'Period', sortKey: 'date' as const },
		{ key: 'value' as const, label: 'Value', format: ready[0]?.data.unit ?? ('percent' as const) }
	]);
</script>

<ChartFrame {title} {description} block={ready[0]?.data} empty={!dates.length} table={{ columns, rows }}>
	{#each ready as p, i (p.label)}
		<div>
			<h4>{p.label}</h4>
			{#if i > 0 && p.data.headline}<p>{p.data.headline}.</p>{/if}
			<LinePanel
				bind:at
				named={p.data.nominal.length > 1}
				marks={3}
				exact={(v) => fmt.byUnit(v, p.data.unit, true)}
				height={150}
				from={dates[0]}
				to={dates[dates.length - 1]}
				grain={p.data.grain}
				{y}
				format={(v) => fmt.byUnit(v, p.data.unit)}
				label={altText('Line chart', p.label, p.data, description)}
				lines={p.data.nominal.map((s, n) => ({
					key: s.key,
					label: s.label,
					color: seriesCssColor(s.key, n),
					strong: true,
					parts: segments(s.points, cutsFor(s.key, p.data.events))
				}))}
			/>
			<!-- The frame prints the first panel's. -->
			{#if i > 0}{#each countingNotes(p.data) as n (n.text)}<p><Cited {...n} /></p>{/each}{/if}
		</div>
	{/each}
</ChartFrame>

<style>
	h4 {
		margin: 0;
		font-size: var(--text-sm);
	}
	p {
		font-size: var(--text-xs);
		color: var(--ink-2);
		max-width: 65ch;
	}
</style>
