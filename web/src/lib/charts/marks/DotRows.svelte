<!--
	Rows of dots on one shared axis, drawn in HTML. One dot per value: before and after,
	one per government, or a share against a common line.
-->
<script module lang="ts">
	export interface Dot {
		value: number;
		/** A CSS colour. */
		color: string;
		/** Names the dot in its hover text and, with `shape`, tells it apart without colour. */
		name: string;
		shape?: 'circle' | 'ring' | 'square' | 'diamond';
		/** Its words in the key. Default: `name`. */
		key?: string;
		/** Hover text. Default: the name and the value. */
		tip?: string;
	}
	export interface DotRow {
		label: string;
		note?: string | null;
		dots: Dot[];
		/** Printed at the right-hand edge. */
		value?: string;
	}
</script>

<script lang="ts">
	import { linear } from '../scale.ts';
	import { roving } from './roving.ts';

	interface Props {
		rows: DotRow[];
		format: (v: number) => string;
		label: string;
		/** Join each row's lowest and highest dot. */
		joined?: boolean;
		/** A vertical line all rows are read against. */
		guide?: { value: number; label: string };
		max?: number;
	}
	let { rows, format, label, joined = false, guide, max }: Props = $props();
	const scale = $derived(linear(0, Math.max(max ?? 0, ...rows.flatMap((r) => r.dots.map((d) => d.value))), 4));
	/** The key, when rows hold more than one kind of dot. */
	const kinds = $derived([...new Map(rows.flatMap((r) => r.dots).sort((a, b) => Number(!!a.key) - Number(!!b.key)).map((d) => [d.name, d])).values()]);
	const range = (r: DotRow) => r.dots.map((d) => scale.at(d.value));
</script>

{#if kinds.length > 1}
	<ul class="key">
		{#each kinds as k (k.name)}<li><span class={['dot', k.shape]} style:--c={k.color}></span>{k.key ?? k.name}</li>{/each}
	</ul>
{/if}
<div role="group" aria-label={label} {@attach roving} class={{ valued: rows.some((r) => r.value) }}>
	<div class="axis">
		<span></span>
		<span class="track">
			{#each scale.ticks as t (t)}<i style:left="{scale.at(t)}%">{format(t)}</i>{/each}
		</span>
	</div>
	{#each rows as r, i (i)}
		<div class="row">
			<span class="label">{r.label}{#if r.note}<small>{r.note}</small>{/if}</span>
			<span class="track">
				{#each scale.ticks as t (t)}<i class="grid" style:left="{scale.at(t)}%"></i>{/each}
				{#if guide}<i class="guide" style:left="{scale.at(guide.value)}%"></i>{/if}
				{#if joined && r.dots.length > 1}
					<i class="join" style:left="{Math.min(...range(r))}%" style:right="{100 - Math.max(...range(r))}%"></i>
				{/if}
				{#each r.dots as d (d.name)}
					<!-- svelte-ignore a11y_no_noninteractive_tabindex (arrow keys read each dot) -->
					<b role="img" tabindex={i === 0 && d === r.dots[0] ? 0 : -1} aria-label="{r.label}, {d.tip ?? `${d.name}: ${format(d.value)}`}" class={['dot', d.shape, { 'tip-left': scale.at(d.value) > 55 }]} style:left="{scale.at(d.value)}%" style:--c={d.color} data-tip={d.tip ?? `${d.name}: ${format(d.value)}`}></b>
				{/each}
			</span>
			{#if r.value}<span class="value">{r.value}</span>{/if}
		</div>
	{/each}
	{#if guide}<p><i></i>{guide.label}</p>{/if}
</div>

<style>
	.axis,
	.row {
		display: grid;
		grid-template-columns: minmax(8rem, 34%) 1fr;
		gap: var(--s4);
		align-items: center;
		font-size: var(--text-sm);
		line-height: 1.25;
	}
	.valued .axis,
	.valued .row {
		grid-template-columns: minmax(8rem, 34%) 1fr minmax(5.5rem, max-content);
	}
	.row {
		padding: 0.3rem 0;
		border-top: 1px solid var(--rule);
	}
	.track {
		position: relative;
		height: 1.25rem;
		margin-inline: 6px;
	}
	.axis .track i {
		position: absolute;
		transform: translateX(-50%);
		font-style: normal;
		font-size: 0.75rem;
		color: var(--ink-2);
		white-space: nowrap;
	}
	small {
		display: block;
		color: var(--ink-2);
		font-size: 0.75rem;
	}
	.grid,
	.guide {
		position: absolute;
		top: -0.3rem;
		bottom: -0.3rem;
		border-left: 1px solid var(--rule);
	}
	.guide {
		border-left: 1.5px dashed var(--ink);
	}
	.join {
		position: absolute;
		top: calc(50% - 1px);
		border-top: 2px solid var(--axis);
	}
	.dot {
		width: 11px;
		height: 11px;
	}
	/* The shape is a pseudo-element, so clipping it does not clip the dot's tooltip. */
	.dot::before {
		content: '';
		position: absolute;
		inset: 0;
		border-radius: 50%;
		background: var(--c);
		box-shadow: 0 0 0 1.5px var(--surface);
	}
	b.dot {
		position: absolute;
		top: calc(50% - 5.5px);
		margin-left: -5.5px;
	}
	.ring::before {
		background: var(--surface);
		border: 2.5px solid var(--c);
	}
	.square::before {
		border-radius: 1px;
	}
	.diamond::before {
		inset: -2px;
		border-radius: 0;
		clip-path: polygon(50% 0, 100% 50%, 50% 100%, 0 50%);
	}
	.value {
		font-variant-numeric: tabular-nums;
		text-align: right;
	}
	.key {
		list-style: none;
		padding: 0;
		display: flex;
		flex-wrap: wrap;
		gap: var(--s1) var(--s4);
		font-size: var(--text-xs);
	}
	.key .dot {
		position: relative;
		display: inline-block;
		margin-right: 0.4rem;
		vertical-align: -1px;
	}
	p {
		font-size: var(--text-xs);
		color: var(--ink-2);
		margin-top: var(--s2);
	}
	p i {
		display: inline-block;
		height: 0.9em;
		border-left: 1.5px dashed var(--ink);
		margin-right: 0.4rem;
		vertical-align: -1px;
	}
	@media (max-width: 40rem) {
		.axis,
		.row {
			gap: var(--s2);
			grid-template-columns: 7.5rem 1fr;
			font-size: var(--text-xs);
			overflow-wrap: anywhere;
		}
		/* With a printed value there are three columns: the name moves above the dots. */
		.valued .axis,
		.valued .row {
			grid-template-columns: 1fr 4.6rem;
			row-gap: 0;
		}
		.valued .axis > :first-child {
			display: none;
		}
		.valued .label {
			grid-column: 1 / -1;
		}
	}
</style>
