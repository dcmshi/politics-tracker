<!--
	Small multiples: one panel per series, that series in accent and every other in grey
	behind it. One scale for all by default. A phone shows up to four panels, or one at a
	time with a menu when there are more.
-->
<script lang="ts">
	import Segmented from '#lib/components/Segmented.svelte';
	import type { TimeSeriesData } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import ChartFrame from './ChartFrame.svelte';
	import { countingNotes, cutsFor, segments } from './breaks.ts';
	import LinePanel from './marks/LinePanel.svelte';
	import { altText } from './options.ts';
	import { linear } from './scale.ts';
	import { seriesTable } from './tables.ts';

	interface Props {
		title: string;
		description: string;
		/** Uses the per-person view when there is one. */
		data: TimeSeriesData | null | undefined;
		/** Extra controls, before the scale switch. */
		controls?: import('svelte').Snippet;
	}
	let { title, description, data, controls: extra }: Props = $props();
	const id = $props.id();

	let scaleBy = $state<'shared' | 'own'>('shared');
	const series = $derived(data?.real_per_capita ?? data?.nominal ?? []);
	const format = (v: number) => (data?.unit === 'count' && Math.abs(v) >= 1000 ? `${fmt.number(Math.round(v / 100) / 10)}K` : fmt.byUnit(v, data?.unit ?? 'cad'));
	const unitNote = $derived(data?.real_per_capita ? ` Dollars per person, in ${data.real_base_year} dollars.` : '');

	let picked = $state('');
	const shown = $derived(series.some((s) => s.key === picked) ? picked : (series[0]?.key ?? ''));
	const values = (list: typeof series) => list.flatMap((s) => s.points.flatMap((p) => (p[1] === null ? [] : [p[1]])));
	const axis = (list: typeof series) => linear(Math.min(0, ...values(list)), Math.max(0, ...values(list)), 3);
	const shared = $derived(axis(series));
	const dates = $derived(series.flatMap((s) => s.points.map((p) => p[0])).sort());
	const lines = $derived(series.map((s) => ({ key: s.key, label: s.label, parts: segments(s.points, cutsFor(s.key, data!.events)) })));
	const many = $derived(series.length > 4);
</script>

<ChartFrame {title} description="{description}{unitNote}" block={data} empty={!dates.length} table={seriesTable(series, data?.grain ?? 'year', data?.unit ?? 'cad')}>
	{#snippet controls()}
		{@render extra?.()}
		<Segmented
			legend="Vertical scale"
			bind:value={scaleBy}
			options={[
				{ value: 'shared', label: 'Same scale' },
				{ value: 'own', label: 'Own scale' }
			]}
		/>
		{#if many}
			<label class="menu" for="{id}-s">
				Show
				<select id="{id}-s" class="btn" bind:value={() => shown, (v) => (picked = v)}>
					{#each series as s (s.key)}<option value={s.key}>{s.label}</option>{/each}
				</select>
			</label>
		{/if}
	{/snippet}
	<div class="panels">
		{#each series as s (s.key)}
			<div class={{ folded: many && s.key !== shown }}>
				<h4>{s.label}</h4>
				<LinePanel
					from={dates[0]}
					to={dates[dates.length - 1]}
					grain={data!.grain}
					y={scaleBy === 'shared' ? shared : axis([s])}
					{format}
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
	{#each countingNotes(data!) as n (n)}<p>{n}</p>{/each}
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
	p {
		font-size: var(--text-xs);
		color: var(--ink-2);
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
