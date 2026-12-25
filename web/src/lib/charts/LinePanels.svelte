<!--
	Two views of the same lines. "Change": where each stood ten years ago and where it stands
	now, one row each, largest rise first. "Every year": small multiples, one panel per series,
	that series in accent and every other in grey behind it, on one scale by default. A phone
	shows up to four panels, or one at a time with a menu when there are more.
-->
<script lang="ts">
	import { untrack } from 'svelte';
	import Segmented from '#lib/components/Segmented.svelte';
	import type { TimeSeriesData } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import ChartFrame from './ChartFrame.svelte';
	import { cutsFor, segments } from './breaks.ts';
	import DotRows from './marks/DotRows.svelte';
	import LinePanel from './marks/LinePanel.svelte';
	import { altText } from './options.ts';
	import { linear } from './scale.ts';
	import { longRun } from './series.ts';
	import { seriesTable } from './tables.ts';

	interface Props {
		title: string;
		description: string;
		/** Uses the per-person view when there is one. */
		data: TimeSeriesData | null | undefined;
		/** Extra controls, before the scale switch. */
		controls?: import('svelte').Snippet;
		/** Opens with a scale for each panel: for lines so different in size that one scale would draw most of them flat. */
		own?: boolean;
	}
	let { title, description, data, controls: extra, own = false }: Props = $props();
	const id = $props.id();

	let scaleBy = $state<'shared' | 'own'>(untrack(() => (own ? 'own' : 'shared')));
	const series = $derived(data?.real_per_capita ?? data?.nominal ?? []);
	const format = (v: number) => (data?.unit === 'count' && Math.abs(v) >= 1000 && Math.abs(v) < 1e6 ? `${fmt.number(Math.round(v / 100) / 10)}K` : fmt.byUnit(v, data?.unit ?? 'cad'));
	const unitNote = $derived(data?.real_per_capita ? ` Dollars per person, in ${data.real_base_year} dollars.` : '');

	let picked = $state('');
	const shown = $derived(series.some((s) => s.key === picked) ? picked : (series[0]?.key ?? ''));
	const values = (list: typeof series) => list.flatMap((s) => s.points.flatMap((p) => (p[1] === null ? [] : [p[1]])));
	const axis = (list: typeof series) => linear(Math.min(0, ...values(list)), Math.max(0, ...values(list)), 3);
	const shared = $derived(axis(series));
	const dates = $derived(series.flatMap((s) => s.points.map((p) => p[0])).sort());
	const lines = $derived(series.map((s) => ({ key: s.key, label: s.label, parts: segments(s.points, cutsFor(s.key, data!.events)) })));
	const many = $derived(series.length > 4);
	/** The period being read, in every panel at once. */
	let at = $state<string | null>(null);

	/** Periods that are forecasts, not finished or incomplete are shaded, from the last sure value on, and no change is worked out from them. */
	const last = $derived(dates[dates.length - 1]);
	const shades = $derived([
		...(data?.partial_after && data.partial_after <= last ? [{ from: dates.findLast((d) => d < data.partial_after!) ?? data.partial_after, to: last, label: data.partial_label ?? '' }] : []),
		...(data?.incomplete_before && data.incomplete_before > dates[0] ? [{ from: dates[0], to: data.incomplete_before, label: 'Incomplete' }] : [])
	]);
	const finished = (date: string) => (!data?.partial_after || date < data.partial_after) && (!data?.incomplete_before || date >= data.incomplete_before);
	/** A change in words. Shares move by points, and a value below zero has no percentage of its start. */
	const moved = (before: number, now: number) =>
		data!.unit === 'percent'
			? `${now >= before ? '+' : ''}${fmt.number((now - before) * 100)} points`
			: `${now >= before ? '+' : ''}${fmt.byUnit(now - before, data!.unit, true)}${now > 0 ? ` (${fmt.percentChange(now / before - 1).replace(/\.\d/, '')})` : ''}`;

	const LONG_RUN = 10;
	const changes = $derived(
		series
			.flatMap((s) => {
				const change = longRun(s.points.filter((p) => finished(p[0])), cutsFor(s.key, data?.events ?? []), LONG_RUN);
				return change ? [{ label: s.label, ...change, before: change.from[1]!, now: change.to[1]! }] : [];
			})
			.sort((a, b) => b.now - b.before - (a.now - a.before))
	);
	const period = (date: string) => fmt.period(date, data!.grain);
	/** The start most rows share; a row cut later says so under its name. */
	const start = $derived(changes.map((c) => c.from[0]).sort()[0]);
	const canCompare = $derived(changes.length > 1 && data?.grain === 'year');
	let chosen = $state<'change' | 'years' | null>(null);
	/** Prices are taken out only in the per-person view, so only that opens on the change. */
	const view = $derived(!canCompare ? 'years' : (chosen ?? (data?.real_per_capita ? 'change' : 'years')));
</script>

<ChartFrame {title} description="{description}{unitNote}" block={data} empty={!dates.length} table={seriesTable(series, data?.grain ?? 'year', data?.unit ?? 'cad')}>
	{#snippet controls()}
		{@render extra?.()}
		{#if canCompare}
			<Segmented
				legend="View"
				bind:value={() => view, (v) => (chosen = v)}
				options={[
					{ value: 'change', label: `Change over ${LONG_RUN} years` },
					{ value: 'years', label: 'Every year' }
				]}
			/>
		{/if}
		{#if view === 'years'}
		<Segmented
			legend="Vertical scale"
			bind:value={scaleBy}
			options={[
				{ value: 'shared', label: 'Same scale' },
				{ value: 'own', label: 'Own scale' }
			]}
		/>
		{/if}
		{#if many && view === 'years'}
			<label class="menu" for="{id}-s">
				Show
				<select id="{id}-s" class="btn" bind:value={() => shown, (v) => (picked = v)}>
					{#each series as s (s.key)}<option value={s.key}>{s.label}</option>{/each}
				</select>
			</label>
		{/if}
	{/snippet}
	{#if view === 'change'}
		<DotRows
			joined
			{format}
			label={altText('Dumbbell chart', title, data, `${description} Change from ${period(start)}, or from the last change in how a line is counted.`)}
			rows={changes.map((c) => ({
				label: c.label,
				note: c.from[0] > start ? (c.cut ? `since ${period(c.from[0])}, when the count changed` : `since ${period(c.from[0])}`) : null,
				value: moved(c.before, c.now),
				dots: [
					{ name: 'Start', key: c.from[0] > start ? undefined : period(start), value: c.before, color: 'var(--pair-2)', shape: 'ring', tip: `${period(c.from[0])}: ${fmt.byUnit(c.before, data!.unit, true)}` },
					{ name: 'Now', key: period(c.to[0]), value: c.now, color: 'var(--mark)', tip: `${period(c.to[0])}: ${fmt.byUnit(c.now, data!.unit, true)}` }
				]
			}))}
		/>
	{:else}
	<div class="panels">
		{#each series as s (s.key)}
			<div class={{ folded: many && s.key !== shown }}>
				<h4>{s.label}</h4>
				<LinePanel
					bind:at
					from={dates[0]}
					to={dates[dates.length - 1]}
					grain={data!.grain}
					y={scaleBy === 'shared' ? shared : axis([s])}
					{format}
					{shades}
					exact={(v) => fmt.byUnit(v, data!.unit, true)}
					label={altText('Small line chart', s.label, data, description)}
					lines={(scaleBy === 'shared' ? lines : lines.filter((l) => l.key === s.key)).map((l) => ({
						...l,
						strong: l.key === s.key,
						color: l.key === s.key ? 'var(--mark)' : 'var(--quiet)'
					}))}
				/>
			</div>
		{/each}
	</div>
	{/if}
</ChartFrame>

<style>
	.panels {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(min(15rem, 100%), 1fr));
		gap: var(--s4) var(--s5);
	}
	h4 {
		margin: 0;
		font-size: var(--text-sm);
	}
	.menu {
		display: none;
		font-size: var(--text-xs);
		font-weight: 550;
	}
	select {
		max-width: 14rem;
	}
	@media (max-width: 40rem) {
		.menu {
			display: block;
		}
		.folded {
			display: none;
		}
	}
</style>
