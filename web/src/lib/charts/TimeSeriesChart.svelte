<!-- Lines over time. With `level`, neutral bands behind the lines show who governed. Stops and restarts a line where the way of counting changed, and shades spans whose records are incomplete. -->
<script lang="ts">
	import type { Column } from '#lib/components/DataTable.svelte';
	import Segmented from '#lib/components/Segmented.svelte';
	import { stints, termsIn } from '#lib/data/governments.ts';
	import { loadFile } from '#lib/data/load.ts';
	import { usePage } from '#lib/data/page-context.ts';
	import type { GovernmentsData, Level, Series, TimeSeriesData, Unit } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import { seriesColor, seriesCssColor } from '#lib/design/palette.ts';
	import type { ChartTheme } from '#lib/design/theme.svelte.ts';
	import Chart from './Chart.svelte';
	import ChartFrame from './ChartFrame.svelte';
	import GovernmentKey from './GovernmentKey.svelte';
	import Legend from './Legend.svelte';
	import { cutsFor, segments } from './breaks.ts';
	import { altText, timeAxis, tipRow, tipTitle, tooltip, valueAxis } from './options.ts';
	import { seriesTable } from './tables.ts';

	interface Props {
		title: string;
		description: string;
		data: TimeSeriesData | null | undefined;
		/** The one government the lines are about: shows who held office. Leave out when they mix governments. */
		level?: Level;
		height?: number;
		/** Extra controls, before the dollar switch. */
		controls?: import('svelte').Snippet;
	}
	let { title, description, data, level, height = 340, controls: extra }: Props = $props();

	let view = $state<'real' | 'nominal'>('real');
	const hasReal = $derived(!!data?.real_per_capita?.length);
	const all = $derived((hasReal && view === 'real' ? data?.real_per_capita : data?.nominal) ?? []);
	/** Keys switched off in the legend. */
	let hidden = $state<string[]>([]);
	const series = $derived(all.filter((s) => !hidden.includes(s.key)));
	const colorIndex = $derived(new Map(all.map((s, i) => [s.key, i])));
	const unit: Unit = $derived(data?.unit ?? 'cad');
	const hasValues = $derived(series.some((s) => s.points.some((p) => p[1] !== null)));

	const span = $derived.by(() => {
		const dates = series.flatMap((s) => s.points.map((p) => p[0])).sort();
		return dates.length ? { first: dates[0], last: dates[dates.length - 1] } : null;
	});
	const within = (date: string) => !!span && date > span.first && date <= span.last;
	const markers = $derived((data?.events ?? []).filter((e) => within(e.date)));

	const page = usePage();
	let governments = $state.raw<GovernmentsData | null>(null);
	$effect(() => {
		if (level) void loadFile({ sample: page.sample() }, 'governments').then((file) => (governments = typeof file === 'string' ? null : file));
	});
	const terms = $derived(level && span ? termsIn(governments, level, span.first, span.last) : []);
	/** Spans drawn shaded: [from, to, words]. */
	const shaded = $derived.by(() => {
		const list: [string, string, string][] = [];
		if (span && data?.incomplete_before && data.incomplete_before > span.first) list.push([span.first, data.incomplete_before, 'Incomplete records']);
		if (span && data?.partial_after && data.partial_after <= span.last) list.push([data.partial_after, span.last, data.partial_label ?? '']);
		return list;
	});

	const viewNote = $derived(
		!hasReal
			? ''
			: view === 'real'
				? `Dollars per person, adjusted for inflation to ${data?.real_base_year ?? 'constant'} dollars.`
				: 'Total dollars as published, not adjusted for inflation or population.'
	);

	/** True when a value has no neighbour to draw a line to, so it needs a dot to be seen. */
	const alone = (points: Series['points'], i: number) =>
		points[i][1] !== null && (points[i - 1]?.[1] ?? null) === null && (points[i + 1]?.[1] ?? null) === null;

	const option = $derived((t: ChartTheme, narrow: boolean) => {
		// Few lines and enough room: name each line at its end as well as in the key.
		const named = !narrow && all.length > 1 && all.length <= 4;
		const days = (from: string, to: string) => (Date.parse(to) - Date.parse(from)) / 864e5;
		/** Bands with every second one shaded, named at the foot, where few lines run. A name is printed only where its band is wide enough. */
		const bands = stints(terms).map((s, i) => {
			const from = s.start > span!.first ? s.start : span!.first;
			const to = s.end && s.end < span!.last ? s.end : span!.last;
			const room = (days(from, to) / Math.max(days(span!.first, span!.last), 1)) * (narrow ? 300 : 760);
			return [
				{ xAxis: from, name: room > 6.5 * s.name.length ? s.name : '', label: { position: 'insideBottom' as const }, itemStyle: { opacity: i % 2 ? 0 : 0.055 } },
				{ xAxis: to }
			];
		});
		const dots = series.every((s) => s.points.length <= (narrow ? 8 : 16));
		return {
			textStyle: { fontFamily: t.font },
			grid: {
				top: 16,
				right: named ? 16 + Math.min(150, 7 * Math.max(...series.map((s) => s.label.length))) : 16,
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
				...series.flatMap((s) => {
					const parts = segments(s.points, cutsFor(s.key, data!.events));
					return parts.map((points, part) => ({
						name: s.label,
						type: 'line' as const,
						data: points,
						color: seriesColor(t, s.key, colorIndex.get(s.key)),
						lineStyle: { width: 2 },
						symbol: 'circle',
						symbolSize: (_: unknown, p: { dataIndex: number }) => (dots || alone(points, p.dataIndex) ? 8 : 0),
						itemStyle: { borderColor: t.surface, borderWidth: 2 },
						showSymbol: dots || points.some((_, i) => alone(points, i)),
						connectNulls: false,
						endLabel: {
							show: named && part === parts.length - 1,
							formatter: s.label,
							color: t.ink,
							fontFamily: t.font,
							fontSize: 12,
							width: 150,
							overflow: 'break' as const
						},
						labelLayout: { moveOverlap: 'shiftY' as const }
					}));
				}),
				// A separate series, so hiding a line in the legend keeps the markers.
				{
					type: 'line' as const,
					data: [],
					silent: true,
					tooltip: { show: false },
					markArea: {
						silent: true,
						itemStyle: { color: t.ink, opacity: 0.07 },
						label: { color: t.ink2, fontFamily: t.font, fontSize: 11, position: 'insideTop' as const },
						data: [...bands, ...shaded.map(([from, to, name]) => [{ xAxis: from, name }, { xAxis: to }])]
					},
					markLine: {
						silent: true,
						symbol: 'none',
						lineStyle: { color: t.ink2, width: 1, type: 'dotted' as const },
						label: { color: t.ink2, fontFamily: t.font, fontSize: 11, position: 'insideEndBottom' as const },
						data: [
							...terms.filter((g) => within(g.start_date)).map((g) => ({ xAxis: g.start_date, label: { show: false } })),
							...markers.map((m) => ({
								xAxis: m.date,
								label: { formatter: m.label, ...(m.kind === 'break' ? { color: t.ink, fontWeight: 650 as const } : {}) },
								...(m.kind === 'break' ? { lineStyle: { color: t.ink, width: 1.5, type: 'dashed' as const } } : {})
							}))
						]
					}
				}
			]
		};
	});
</script>

<ChartFrame {title} {description} block={data} empty={!hasValues} table={seriesTable(series, data?.grain ?? 'year', unit)}>
	{#snippet controls()}
		{@render extra?.()}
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
	<Chart {option} {height} label={altText('Line chart', title, data, `${description} ${viewNote}`)} />
	<GovernmentKey {terms} />
</ChartFrame>

<style>
	.note {
		font-size: var(--text-xs);
		color: var(--ink-2);
	}
</style>
