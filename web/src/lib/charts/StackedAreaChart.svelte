<!-- Parts of a whole over time (StackedAreaData): one column per period, as shares or as amounts. -->
<script lang="ts">
	import { untrack } from 'svelte';
	import Segmented from '#lib/components/Segmented.svelte';
	import type { Series, StackedAreaData } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import { NEUTRAL_KEYS, SECTOR_ORDER, seriesCssColor } from '#lib/design/palette.ts';
	import ChartFrame from './ChartFrame.svelte';
	import Legend from './Legend.svelte';
	import StackedColumns, { type StackColumn } from './marks/StackedColumns.svelte';
	import { altText } from './options.ts';
	import { linear, stepped } from './scale.ts';
	import { spaced } from './series.ts';
	import { seriesTable } from './tables.ts';

	interface Props {
		title: string;
		description: string;
		data: StackedAreaData | null | undefined;
		height?: number;
		/** What it opens on: amounts where the total matters more than the mix. */
		opens?: 'share' | 'amount';
	}
	let { title, description, data, height = 320, opens = 'share' }: Props = $props();

	let view = $state<'share' | 'amount'>(untrack(() => opens));
	const unit = $derived(data?.unit ?? 'cad');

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

	const hasShare = $derived(view === 'share');
	const dates = $derived([...totals.keys()].sort());
	const newest = $derived(dates[dates.length - 1]);
	const labelled = $derived(new Set(spaced(dates, data?.grain === 'year' ? 4 : 3)));
	const valueOf = (s: Series, d: string) => s.points.find((p) => p[0] === d)?.[1] ?? null;
	const y = $derived(hasShare ? stepped(0.25, 1) : linear(0, Math.max(0, ...totals.values())));
	const columns: StackColumn[] = $derived(
		dates.map((d) => ({
			key: d,
			tick: labelled.has(d) ? fmt.period(d, data!.grain) : '',
			values: series.map((s) => (hasShare ? shareOf(d, valueOf(s, d)) : valueOf(s, d)) ?? 0),
			// Top of the stack first, to match what is on screen.
			tip: [`${fmt.period(d, data!.grain)}: ${fmt.byUnit(totals.get(d) ?? null, unit)}`, ...[...series].reverse().map((s) => `${s.key === 'other' ? 'Other' : s.label}: ${fmt.percent(shareOf(d, valueOf(s, d)))}, ${fmt.byUnit(valueOf(s, d), unit)}`)].join('\n')
		}))
	);
	/** A change in how one part is counted moves the shares of all of them. */
	const cuts = $derived([...new Map((data?.events ?? []).filter((e) => e.kind === 'break').map((e) => [e.date, { key: e.date, label: e.label }])).values()]);

	const table = $derived(seriesTable(data?.series ?? [], data?.grain ?? 'year', unit));
</script>

<ChartFrame {title} {description} block={data} empty={!hasValues} {table}>
	{#snippet controls()}
		<Segmented
			legend="Measure"
			bind:value={view}
			options={[
				{ value: 'share', label: 'Share of total' },
				{ value: 'amount', label: unit === 'count' ? 'Number' : 'Dollars' }
			]}
		/>
	{/snippet}
	<Legend items={series.map((s, i) => ({ key: s.key, label: s.label, color: seriesCssColor(s.key, i) }))} />
	<StackedColumns
		parts={series.map((s, i) => ({ key: s.key, label: s.label, color: seriesCssColor(s.key, i) }))}
		{columns}
		{y}
		{cuts}
		{height}
		format={(v) => fmt.byUnit(v, hasShare ? 'percent' : unit)}
		ends={series.map((s) => `${s.key === 'other' ? 'Other' : s.label} ${hasShare ? fmt.percent(shareOf(newest, valueOf(s, newest)), 0) : fmt.byUnit(valueOf(s, newest), unit)}`)}
		label={altText('Stacked columns', title, data, description)}
	/>
</ChartFrame>
