<script lang="ts">
	import type { Column } from '#lib/components/DataTable.svelte';
	import Segmented from '#lib/components/Segmented.svelte';
	import type { Series, StackedAreaData } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import { NEUTRAL_KEYS, SECTOR_ORDER, seriesColor, seriesCssColor } from '#lib/design/palette.ts';
	import type { ChartTheme } from '#lib/design/theme.svelte.ts';
	import Chart from './Chart.svelte';
	import ChartFrame from './ChartFrame.svelte';
	import Legend from './Legend.svelte';
	import { timeAxis, tipRow, tipTitle, tooltip, valueAxis } from './options.ts';

	interface Props {
		title: string;
		description: string;
		data: StackedAreaData | null | undefined;
		height?: number;
	}
	let { title, description, data, height = 360 }: Props = $props();

	let view = $state<'share' | 'amount'>('share');

	const sum = (s: Series) => s.points.reduce((a, p) => a + (p[1] ?? 0), 0);

	/** Fixed order for sectors; everything past eight named parts becomes "Other". */
	const series = $derived.by(() => {
		if (!data) return [];
		const rank = (s: Series) => {
			const i = SECTOR_ORDER.indexOf(s.key);
			return i < 0 ? SECTOR_ORDER.length : i;
		};
		const named = data.series.filter((s) => !NEUTRAL_KEYS.has(s.key));
		const keep = new Set(
			named.length <= 8 ? named : [...named].sort((a, b) => sum(b) - sum(a)).slice(0, 8)
		);
		const rest = data.series.filter((s) => !keep.has(s));
		const kept = named.filter((s) => keep.has(s)).sort((a, b) => rank(a) - rank(b));
		if (!rest.length) return kept;
		const totals = new Map<string, number>();
		for (const s of rest) for (const [d, v] of s.points) totals.set(d, (totals.get(d) ?? 0) + (v ?? 0));
		const label = rest.length === 1 ? rest[0].label : `Other (${rest.map((r) => r.label.toLowerCase()).filter((l) => l !== 'other').join(', ')})`;
		return [...kept, { key: 'other', label, points: [...totals].sort((a, b) => (a[0] < b[0] ? -1 : 1)) } satisfies Series];
	});

	const totals = $derived.by(() => {
		const m = new Map<string, number>();
		for (const s of series) for (const [d, v] of s.points) m.set(d, (m.get(d) ?? 0) + (v ?? 0));
		return m;
	});
	const hasValues = $derived([...totals.values()].some((v) => v > 0));
	const shareOf = (d: string, v: number | null) => {
		const total = totals.get(d);
		return v === null || !total ? null : v / total;
	};

	const option = $derived((t: ChartTheme) => ({
		textStyle: { fontFamily: t.font },
		grid: { top: 16, right: 16, bottom: 8, left: 4, outerBoundsMode: 'same' as const, outerBoundsContain: 'axisLabel' as const },
		tooltip: {
			...tooltip(t),
			trigger: 'axis' as const,
			axisPointer: { lineStyle: { color: t.ink, type: 'solid' as const } },
			formatter: (items: { seriesIndex: number; seriesName: string; color: string; dataIndex: number }[]) => {
				const at = (i: (typeof items)[number]) => series[i.seriesIndex].points[i.dataIndex];
				const day = at(items[0])[0];
				// Top of the stack first, to match what is on screen.
				const rows = [...items].reverse().map((i) => {
					const v = at(i)[1];
					return tipRow(i.seriesName, `${fmt.percent(shareOf(day, v))}  ${fmt.cadCompact(v)}`, i.color);
				});
				return tipTitle(`${fmt.period(day, data!.grain)}: ${fmt.cadCompact(totals.get(day))}`) + rows.join('');
			}
		},
		xAxis: { ...timeAxis(t, data!.grain), boundaryGap: [0, 0] },
		yAxis: { ...valueAxis(t, (v) => fmt.byUnit(v, view === 'share' ? 'percent' : 'cad')), ...(view === 'share' ? { max: 1, interval: 0.25 } : {}) },
		series: series.map((s, i) => ({
			name: s.label,
			type: 'line' as const,
			stack: 'total',
			data: s.points.map(([d, v]) => [d, view === 'share' ? shareOf(d, v) : v]),
			color: seriesColor(t, s.key, i),
			// The surface-coloured line leaves a gap between neighbouring areas.
			lineStyle: { width: 2, color: t.surface },
			areaStyle: { opacity: 1 },
			symbol: 'none',
			emphasis: { disabled: true }
		}))
	}));

	type TableRow = Record<string, string | number | null>;
	const table = $derived.by(() => {
		const byDate = new Map<string, TableRow>();
		for (const s of data?.series ?? [])
			for (const [d, v] of s.points) {
				const row = byDate.get(d) ?? { date: d, period: fmt.period(d, data!.grain) };
				row[s.key] = v;
				byDate.set(d, row);
			}
		const columns: Column<TableRow>[] = [
			{ key: 'period', label: 'Period', sortKey: 'date' },
			...(data?.series ?? []).map((s) => ({ key: s.key, label: s.label, format: 'cad' as const }))
		];
		return { columns, rows: [...byDate.values()].sort((a, b) => (String(a.date) < String(b.date) ? 1 : -1)) };
	});
</script>

<ChartFrame {title} {description} sources={data?.sources} state={!data ? 'missing' : hasValues ? 'ready' : 'empty'} {table}>
	{#snippet controls()}
		<Segmented
			legend="Measure"
			bind:value={view}
			options={[
				{ value: 'share', label: 'Share of total' },
				{ value: 'amount', label: 'Dollars' }
			]}
		/>
	{/snippet}
	<Legend items={series.map((s, i) => ({ key: s.key, label: s.label, color: seriesCssColor(s.key, i) }))} />
	<Chart {option} {height} label="Stacked area chart: {title}. {description}" />
</ChartFrame>
