<!-- Lines over time. With `level`, neutral bands behind the lines show who governed. Stops and restarts a line where the way of counting changed, and shades spans whose records are incomplete.
	Monthly and quarterly lines carry the average of a year in front, since single months hide the direction. Totals of very different size get a plot each, with scales of their own. -->
<script lang="ts">
	import type { Column } from '#lib/components/DataTable.svelte';
	import Segmented from '#lib/components/Segmented.svelte';
	import { stints, termsIn } from '#lib/data/governments.ts';
	import { LEVELS } from '#lib/data/levels.ts';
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
	import { cutsFor, incompleteLine, segments } from './breaks.ts';
	import LinePanel from './marks/LinePanel.svelte';
	import { altText, timeAxis, tipNote, tipRow, tipTitle, tooltip, valueAxis } from './options.ts';
	import { linear } from './scale.ts';
	import { farApart, PER_YEAR, pointAt, spaced, stopsOf, trailing, usualTop } from './series.ts';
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
	/** Where a line ends, for telling whether another goes on after it: the year alone in a chart of years. */
	const ends = (date = '') => (data?.grain === 'year' ? date.slice(0, 4) : date);
	const within = (date: string) => !!span && date > span.first && date <= span.last;
	const cuts = $derived((key: string) => cutsFor(key, data?.events ?? []));

	/** Averages of the past year, one for each line, when the grain is finer than a year. */
	const size = $derived(PER_YEAR[data?.grain ?? 'year'] ?? 0);
	const averages: Series[] = $derived(
		size ? series.map((s) => ({ key: `${s.key}_average`, label: `${s.label}, ${size}-${data!.grain} average`, points: trailing(s.points, cuts(s.key), size) })).filter((s) => s.points.some((p) => p[1] !== null)) : []
	);
	const averageOf = $derived(new Map(averages.map((s) => [s.key.replace(/_average$/, ''), s])));

	/** Governments whose totals one axis would draw flat. Only their totals: other lines, and figures per person, are drawn together to be compared. */
	const apart = $derived(series.length > 1 && series.every((s) => s.key in LEVELS) && !(hasReal && view === 'real') && unit !== 'percent' && farApart(series.map((s) => s.points)));
	let at = $state<string | null>(null);

	/** The top of the axis without the extreme years, when there are any. */
	const usual = $derived(series.length === 1 && data?.grain === 'year' && !apart ? usualTop(series[0].points) : null);
	let range = $state<'all' | 'usual'>('all');
	const top = $derived(usual !== null && range === 'usual' ? linear(0, usual * 1.08).max : null);
	const beyond = $derived(top === null ? [] : series[0].points.filter((p) => (p[1] ?? 0) > top));

	const dates = $derived(stopsOf(series.map((s) => s.points), data?.grain ?? 'year'));
	/** One mark for each day, also where a change cut several lines. */
	const markers = $derived([...new Map((data?.events ?? []).filter((e) => within(e.date)).map((e) => [e.date, e])).values()]);

	const page = usePage();
	let governments = $state.raw<GovernmentsData | null>(null);
	$effect(() => {
		if (level) void loadFile({ sample: page.sample() }, 'governments').then((file) => (governments = typeof file === 'string' ? null : file));
	});
	/** The pandemic years, as this government counts its years. */
	const marked = $derived(governments?.levels.find((l) => l.level === level)?.marked.filter((m) => span && m.start_date <= span.last && m.end_date > span.first) ?? []);
	const terms = $derived(level && span ? termsIn(governments, level, span.first, span.last) : []);
	/** Spans drawn shaded: [from, to, words, the one line they are about if not all]. */
	const shaded = $derived.by(() => {
		const list: [string, string, string, string?][] = [];
		const about = data?.incomplete_series;
		if (span && data?.incomplete_before && data.incomplete_before > span.first && (!about || series.some((s) => s.key === about)))
			list.push([span.first, data.incomplete_before, about ? `${incompleteLine(data)}: incomplete records` : 'Incomplete records', about]);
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

	const drawnNote = $derived(averages.length ? `Thick line: average of the past ${size} ${data!.grain}s. Thin line: each ${data!.grain}.` : '');
	/** Unit and basis, for the foot of a tooltip. */
	const tipWords = $derived(
		[hasReal ? (view === 'real' ? `Per person, in ${data?.real_base_year} dollars` : 'Total as published') : unit === 'cad' ? 'Dollars as published' : unit === 'cad_each' ? 'Dollars for each one' : '', ...new Set((data?.sources ?? []).flatMap((s) => (s.basis && unit !== 'count' ? [`counted as ${s.basis.label}`] : [])))]
			.filter(Boolean)
			.join('; ')
	);
	const say = (date: string) =>
		`${fmt.period(date, data!.grain)}: ${series.map((s) => `${s.label} ${fmt.byUnit(pointAt(s.points, date, data!.grain)?.[1] ?? null, unit, true)}`).join(', ')}`;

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
				{ xAxis: from, name: !narrow && room > 6.5 * s.name.length ? s.name : '', label: { position: 'insideBottom' as const }, itemStyle: { opacity: i % 2 ? 0 : 0.055 } },
				{ xAxis: to }
			];
		});
		const placed = (date: string) => days(span!.first, date) / Math.max(days(span!.first, span!.last), 1);
		/** Room between two marks, and whether their names, or even their years, would run into each other. */
		const gap = (i: number) => (placed(markers[i].date) - placed(markers[i - 1].date)) * (narrow ? 270 : 760);
		const crowded = markers.some((m, i) => i > 0 && gap(i) < 3.5 * (m.label.length + markers[i - 1].label.length));
		const tight = markers.some((_, i) => i > 0 && gap(i) < 34);
		const dots = series.every((s) => s.points.length <= (narrow ? 8 : 16));
		return {
			textStyle: { fontFamily: t.font },
			grid: {
				// Room above the plot for the names of breaks and marked years.
				top: 16 + (markers.length ? 16 : 0) + (marked.length ? 16 : 0),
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
				formatter: (items: { value: [string, number | null] }[]) => {
					const date = items[0]?.value[0];
					const row = (s: Series, color: string) => {
						const p = pointAt(s.points, date, data!.grain);
						return p ? tipRow(p[0] === date ? s.label : `${s.label}, ${fmt.period(p[0], data!.grain)}`, p[1] === null ? 'no figure' : fmt.byUnit(p[1], unit, true), color) : '';
					};
					return (
						tipTitle(fmt.period(date, data!.grain)) +
						series.map((s) => row(s, seriesColor(t, s.key, colorIndex.get(s.key))) + (averageOf.has(s.key) ? row(averageOf.get(s.key)!, seriesColor(t, s.key, colorIndex.get(s.key))) : '')).join('') +
						tipNote(tipWords, t)
					);
				}
			},
			xAxis: timeAxis(t, data!.grain, data!.grain === 'year' ? spaced(dates, narrow ? 4 : 7) : undefined),
			yAxis: { ...valueAxis(t, (v) => fmt.byUnit(v, unit)), ...(top === null ? {} : { max: top }) },
			series: [
				...series.flatMap((s) => {
					const parts = segments(s.points, cutsFor(s.key, data!.events));
					return parts.map((points, part) => ({
						name: s.label,
						type: 'line' as const,
						data: points,
						color: seriesColor(t, s.key, colorIndex.get(s.key)),
						lineStyle: averageOf.has(s.key) ? { width: 1, opacity: 0.45 } : { width: 2 },
						clip: true,
						symbol: 'circle',
						symbolSize: (_: unknown, p: { dataIndex: number }) => (dots || alone(points, p.dataIndex) ? 8 : 0),
						itemStyle: { borderColor: t.surface, borderWidth: 2 },
						showSymbol: dots || points.some((_, i) => alone(points, i)),
						connectNulls: false,
						endLabel: {
							show: named && part === parts.length - 1,
							// A line that ends before the others would have its name on top of them. A year that starts in
							// January and one that starts in April of the same year end together.
							offset: ends(points[points.length - 1]?.[0]) < ends(span!.last) ? [-18, -14] : [0, 0],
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
				...averages.flatMap((s) => {
					const key = s.key.replace(/_average$/, '');
					return segments(s.points, cuts(key)).map((points) => ({
						name: s.label,
						type: 'line' as const,
						data: points,
						color: seriesColor(t, key, colorIndex.get(key)),
						lineStyle: { width: 2.5 },
						symbol: 'none',
						silent: true,
						z: 3
					}));
				}),
				...(beyond.length
					? [
							{
								name: 'beyond',
								type: 'scatter' as const,
								data: beyond.map((p) => [p[0], top]),
								symbol: 'triangle',
								symbolSize: 11,
								symbolOffset: [0, 6],
								color: seriesColor(t, series[0].key, 0),
								silent: true,
								label: {
									show: true,
									position: 'right' as const,
									distance: 6,
									color: t.ink,
									fontFamily: t.font,
									fontSize: 12,
									formatter: (p: { dataIndex: number }) => `${fmt.byUnit(beyond[p.dataIndex][1], unit)} in ${fmt.period(beyond[p.dataIndex][0], data!.grain)}, off the scale`
								}
							}
						]
					: []),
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
						data: [
							...bands,
							...marked.map((m) => [
								{
									xAxis: m.start_date > span!.first ? m.start_date : span!.first,
									name: m.label,
									itemStyle: { color: 'transparent', borderColor: t.axis, borderWidth: 1, borderType: 'dashed' as const, opacity: 1 },
									label: { position: 'top' as const, distance: 4 }
								},
								{ xAxis: m.end_date < span!.last ? m.end_date : span!.last }
							]),
							...shaded.map(([from, to, name]) => [{ xAxis: from, name }, { xAxis: to }])
						]
					},
					markLine: {
						silent: true,
						symbol: 'none',
						lineStyle: { color: t.ink2, width: 1, type: 'dotted' as const },
						label: { color: t.ink2, fontFamily: t.font, fontSize: 11, position: 'end' as const, rotate: 0, distance: marked.length ? 19 : 4 },
						data: [
							...terms.filter((g) => within(g.start_date)).map((g) => ({ xAxis: g.start_date, label: { show: false } })),
							...markers.map((m) => ({
								xAxis: m.date,
								// Several names do not fit side by side on a phone: the year, which the note below starts with.
								label: { formatter: crowded || (narrow && markers.length > 1) ? (tight ? `’${m.date.slice(2, 4)}` : m.date.slice(0, 4)) : m.label, align: placed(m.date) > 0.8 ? ('right' as const) : placed(m.date) < 0.15 ? ('left' as const) : ('center' as const), ...(m.kind === 'break' ? { color: t.ink, fontWeight: 650 as const } : {}) },
								...(m.kind === 'break' ? { lineStyle: { color: t.ink, width: 1.5, type: 'dashed' as const } } : {})
							}))
						]
					}
				}
			]
		};
	});
</script>

<ChartFrame {title} {description} block={data} empty={!hasValues} table={seriesTable([...series, ...averages], data?.grain ?? 'year', unit)}>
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
		{#if usual !== null}
			<Segmented
				legend="Vertical scale"
				bind:value={range}
				options={[
					{ value: 'all', label: 'Every year in full' },
					{ value: 'usual', label: 'Scale to the usual years' }
				]}
			/>
		{/if}
	{/snippet}
	{#if apart}
		<p class="note">Each has a scale of its own: on one scale the smaller would be a flat line. Compare the shapes, not the heights.</p>
		{#each series as s, i (s.key)}
			<div>
				<h4><span style:background={seriesCssColor(s.key, i)}></span>{s.label}</h4>
				<LinePanel
					bind:at
					marks={4}
					height={150}
					from={span!.first}
					to={span!.last}
					grain={data!.grain}
					y={linear(Math.min(0, ...s.points.map((p) => p[1] ?? 0)), Math.max(0, ...s.points.map((p) => p[1] ?? 0)))}
					format={(v) => fmt.byUnit(v, unit)}
					exact={(v) => fmt.byUnit(v, unit, true)}
					shades={shaded.filter(([from, to, , about]) => (!about || about === s.key) && s.points.some((p) => p[1] !== null && p[0] >= from && p[0] < to)).map(([from, to, label]) => ({ from, to, label }))}
					label={altText('Line chart', s.label, data, description)}
					lines={[{ key: s.key, label: s.label, color: seriesCssColor(s.key, i), strong: true, parts: segments(s.points, cuts(s.key)) }]}
				/>
			</div>
		{/each}
	{:else}
	{#if all.length > 1}
		<Legend items={all.map((s, i) => ({ key: s.key, label: s.label, color: seriesCssColor(s.key, i) }))} bind:hidden />
	{/if}
	<Chart {option} {height} label={altText('Line chart', title, data, `${description} ${viewNote} ${drawnNote}`)} stops={dates} {say} />
	{#if drawnNote}<p class="note">{drawnNote}</p>{/if}
	<GovernmentKey {terms} />
	{/if}
</ChartFrame>

<style>
	h4 {
		margin: 0;
		font-size: var(--text-sm);
	}
	h4 span {
		display: inline-block;
		width: 0.65em;
		height: 0.65em;
		border-radius: 2px;
		margin-right: 0.4em;
	}
	.note {
		font-size: var(--text-xs);
		color: var(--ink-2);
	}
</style>
