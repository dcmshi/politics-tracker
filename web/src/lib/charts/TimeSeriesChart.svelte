<script lang="ts">
	import type { Column } from '#lib/components/DataTable.svelte';
	import Segmented from '#lib/components/Segmented.svelte';
	import type { EventMarker, Series, TimeSeriesData, Unit } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import { seriesColor, seriesCssColor } from '#lib/design/palette.ts';
	import type { ChartTheme } from '#lib/design/theme.svelte.ts';
	import Chart from './Chart.svelte';
	import ChartFrame from './ChartFrame.svelte';
	import Legend from './Legend.svelte';
	import { timeAxis, tipRow, tipTitle, tooltip, valueAxis } from './options.ts';

	interface Props {
		title: string;
		description: string;
		data: TimeSeriesData | null | undefined;
		/** Added to data.events, e.g. ELECTIONS.federal. */
		events?: EventMarker[];
		height?: number;
	}
	let { title, description, data, events = [], height = 340 }: Props = $props();

	let view = $state<'real' | 'nominal'>('real');
	const hasReal = $derived(!!data?.real_per_capita?.length);
	const all = $derived((hasReal && view === 'real' ? data?.real_per_capita : data?.nominal) ?? []);
	/** Keys switched off in the legend. */
	let hidden = $state<string[]>([]);
	const series = $derived(all.filter((s) => !hidden.includes(s.key)));
	const colorIndex = $derived(new Map(all.map((s, i) => [s.key, i])));
	const unit: Unit = $derived(data?.unit ?? 'cad');
	const hasValues = $derived(series.some((s) => s.points.some((p) => p[1] !== null)));

	const markers = $derived.by(() => {
		const dates = series.flatMap((s) => [s.points[0]?.[0], s.points.at(-1)?.[0]]).filter((d) => d !== undefined);
		if (!dates.length) return [];
		const first = dates.reduce((a, b) => (a < b ? a : b));
		const last = dates.reduce((a, b) => (a > b ? a : b));
		return [...events, ...(data?.events ?? [])].filter((e) => e.date >= first && e.date <= last);
	});

	const viewNote = $derived(
		!hasReal
			? ''
			: view === 'real'
				? `Dollars per person, adjusted for inflation to ${data?.real_base_year ?? 'constant'} dollars.`
				: 'Total dollars as published, not adjusted for inflation or population.'
	);

	const option = $derived((t: ChartTheme, narrow: boolean) => ({
		textStyle: { fontFamily: t.font },
		grid: {
			top: 16,
			right: 16,
			bottom: 8,
			left: 4,
			outerBoundsMode: 'same' as const,
			outerBoundsContain: 'axisLabel' as const
		},
		tooltip: {
			...tooltip(t),
			trigger: 'axis' as const,
			axisPointer: { lineStyle: { color: t.axis, type: 'solid' as const } },
			formatter: (items: { seriesName: string; color: string; value: [string, number | null] }[]) =>
				tipTitle(fmt.period(items[0]?.value[0], data!.grain)) +
				items.map((i) => tipRow(i.seriesName, fmt.byUnit(i.value[1], unit, true), i.color)).join('')
		},
		xAxis: timeAxis(t, data!.grain),
		yAxis: valueAxis(t, (v) => fmt.byUnit(v, unit)),
		series: [
			...series.map((s) => ({
				name: s.label,
				type: 'line' as const,
				data: s.points,
				color: seriesColor(t, s.key, colorIndex.get(s.key) ?? 0),
				lineStyle: { width: 2 },
				symbol: 'circle',
				symbolSize: (_: unknown, p: { dataIndex: number }) =>
					s.points.length <= (narrow ? 8 : 16) || alone(s.points, p.dataIndex) ? 8 : 0,
				itemStyle: { borderColor: t.surface, borderWidth: 2 },
				// Dots only where there is room, or where a dot is all there is.
				showSymbol: s.points.length <= (narrow ? 8 : 16) || s.points.some((_, i) => alone(s.points, i)),
				connectNulls: false
			})),
			// A separate series, so hiding a line in the legend keeps the markers.
			{
				type: 'line' as const,
				data: [],
				silent: true,
				tooltip: { show: false },
				markLine: {
					silent: true,
					symbol: 'none',
					lineStyle: { color: t.ink2, width: 1, type: 'dotted' as const },
					label: { color: t.ink2, fontFamily: t.font, fontSize: 11, position: 'insideEndBottom' as const },
					data: markers.map((m) => ({ xAxis: m.date, label: { formatter: m.label } }))
				}
			}
		]
	}));

	/** True when a value has no neighbour to draw a line to, so it needs a dot to be seen. */
	const alone = (points: Series['points'], i: number) =>
		points[i][1] !== null && (points[i - 1]?.[1] ?? null) === null && (points[i + 1]?.[1] ?? null) === null;

	type TableRow = Record<string, string | number | null>;
	const table = $derived.by(() => {
		const byDate = new Map<string, TableRow>();
		for (const s of series)
			for (const [d, v] of s.points) {
				const row = byDate.get(d) ?? { date: d, period: fmt.period(d, data!.grain) };
				row[s.key] = v;
				byDate.set(d, row);
			}
		const columns: Column<TableRow>[] = [
			{ key: 'period', label: 'Period', sortKey: 'date' },
			...series.map((s) => ({ key: s.key, label: s.label, format: unit }))
		];
		return { columns, rows: [...byDate.values()].sort((a, b) => (String(a.date) < String(b.date) ? 1 : -1)) };
	});
</script>

<ChartFrame {title} {description} sources={data?.sources} state={!data ? 'missing' : hasValues ? 'ready' : 'empty'} {table}>
	{#snippet controls()}
		{#if hasReal}
			<Segmented
				legend="Dollar measure"
				bind:value={view}
				options={[
					{ value: 'real', label: 'Per person, after inflation' },
					{ value: 'nominal', label: 'Total as published' }
				]}
			/>
			<p class="note">{viewNote}</p>
		{/if}
	{/snippet}
	{#if all.length > 1}
		<Legend items={all.map((s, i) => ({ key: s.key, label: s.label, color: seriesCssColor(s.key, i) }))} bind:hidden />
	{/if}
	<Chart {option} {height} label="Line chart: {title}. {description} {viewNote}" />
</ChartFrame>

<style>
	.note {
		font-size: var(--text-xs);
		color: var(--ink-2);
	}
</style>
