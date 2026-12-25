<!--
	One column per period, split into the same parts from the bottom up, in HTML. A year is one column, so
	nothing is drawn between two years, and a missing year is an empty place.
-->
<script module lang="ts">
	export interface StackPart {
		key: string;
		label: string;
		/** A CSS colour. */
		color: string;
	}
	export interface StackColumn {
		key: string;
		/** Printed under the axis. Empty for a column that goes unlabelled. */
		tick: string;
		/** Hover text. */
		tip: string;
		/** One value per part, in the same order. */
		values: number[];
	}
</script>

<script lang="ts">
	import type { Scale } from '../scale.ts';
	import { roving } from './roving.ts';

	interface Props {
		parts: StackPart[];
		columns: StackColumn[];
		y: Scale;
		format: (v: number) => string;
		/** Words beside each part of the newest column, where there is room. */
		ends: string[];
		/** A line before a column, where the way of counting changed. */
		cuts?: { key: string; label: string }[];
		label: string;
		height?: number;
	}
	let { parts, columns, y, format, ends, cuts = [], label, height = 320 }: Props = $props();

	const width = $derived(100 / Math.max(columns.length, 1));
	/** Cuts so near each other that their names would overlap even on a wide screen: only the years are printed. */
	const crowded = $derived.by(() => {
		const places = cuts.map((cut) => columns.findIndex((c) => c.key >= cut.key) * width).filter((at) => at > 0).sort((a, b) => a - b);
		return places.some((at, i) => i > 0 && at - places[i - 1] < 25);
	});
	const total = $derived((c: StackColumn) => c.values.reduce((a, v) => a + v, 0));
	/** Names beside the newest column, for parts tall enough to hold a line of text. */
	const names = $derived.by(() => {
		const newest = columns.at(-1);
		let below = 0;
		return (newest?.values ?? []).flatMap((v, i) => {
			const from = y.at(below);
			below += v;
			const tall = y.at(below) - from;
			return (tall / 100) * height >= 14 ? [{ text: ends[i], at: from + tall / 2, key: parts[i].key }] : [];
		});
	});
</script>

<div class="box">
	<div class={['wrap', { cut: cuts.length, crowded }]} role="group" aria-label={label} {@attach roving}>
		<div class="plot" style:height="{height}px">
			{#each y.ticks as t (t)}<div class={['grid', { zero: t === 0 }]} style:bottom="{y.at(t)}%"><span>{format(t)}</span></div>{/each}
			<div class="columns">
				{#each columns as c, i (c.key)}
					<!-- svelte-ignore a11y_no_noninteractive_tabindex (arrow keys read each column) -->
					<div role="img" aria-label={c.tip} tabindex={i === columns.length - 1 ? 0 : -1} class={['slot', { 'tip-left': i > columns.length / 2 }]} data-tip={c.tip}>
						<div class="stack" style:height="{y.at(total(c))}%">
							{#each parts as p, n (p.key)}{#if c.values[n] > 0}<span style:flex-grow={c.values[n]} style:background={p.color}></span>{/if}{/each}
						</div>
					</div>
				{/each}
			</div>
			{#each cuts as cut, i (i)}
				{const at = $derived(columns.findIndex((c) => c.key >= cut.key) * width)}
				{#if at > 0}<div class={['line', { flip: at > 60, up: crowded && i % 2 }]} style:left="{at}%"><span class={{ long: cuts.length > 1 }}>{cut.label}</span>{#if cuts.length > 1}<span class="short">{cut.key.slice(0, 4)}</span>{/if}</div>{/if}
			{/each}
			<div class="names" aria-hidden="true">{#each names as n (n.key)}<span style:bottom="{n.at}%">{n.text}</span>{/each}</div>
		</div>
		<div class="ticks">{#each columns as c, i (c.key)}{#if c.tick}<span class={{ end: i === columns.length - 1 }} style:left="{(i + 0.5) * width}%">{c.tick}</span>{/if}{/each}</div>
	</div>
</div>

<style>
	.box {
		container-type: inline-size;
	}
	.wrap {
		--gutter: 3rem;
		--names: 0rem;
		font-size: 0.75rem;
	}
	.plot,
	.ticks {
		position: relative;
		margin: 0 var(--names) 0 var(--gutter);
	}
	.plot {
		margin-top: 0.75rem;
	}
	.cut .plot {
		margin-top: 1.6rem;
	}
	.crowded .plot {
		margin-top: 2.6rem;
	}
	.grid {
		position: absolute;
		inset-inline: 0;
		border-bottom: 1px solid var(--rule);
	}
	.grid.zero {
		border-color: var(--axis);
	}
	.grid span {
		position: absolute;
		right: calc(100% + 6px);
		bottom: -0.7em;
		color: var(--ink-2);
		white-space: nowrap;
	}
	.columns {
		position: absolute;
		inset: 0;
		display: flex;
	}
	.slot {
		flex: 1 1 0;
		min-width: 0;
		display: flex;
		align-items: flex-end;
		justify-content: center;
	}
	/* Parts are parted by the surface showing through, never by an outline. */
	.stack {
		display: flex;
		flex-direction: column-reverse;
		gap: 1.5px;
		width: 80%;
		max-width: 44px;
	}
	.stack span {
		flex: 0 1 0;
		min-height: 0;
	}
	.slot:hover .stack {
		filter: brightness(0.92);
	}
	.line {
		position: absolute;
		top: -0.4rem;
		bottom: 0;
		border-left: 1.5px dashed var(--ink);
		pointer-events: none;
	}
	.line span {
		position: absolute;
		bottom: 100%;
		left: -0.2rem;
		white-space: nowrap;
		font-weight: 600;
	}
	.line.up {
		top: -1.4rem;
	}
	.line.flip span {
		left: auto;
		right: -0.2rem;
	}
	/* Several names do not fit side by side on a phone: the year, which the note below starts with. */
	.long {
		display: none;
	}
	.names {
		display: none;
	}
	.names span {
		position: absolute;
		left: calc(100% + 0.5rem);
		transform: translateY(50%);
		white-space: nowrap;
	}
	.ticks {
		height: 1.4em;
		margin-top: 4px;
		color: var(--ink-2);
	}
	.ticks span {
		position: absolute;
		transform: translateX(-50%);
		white-space: nowrap;
	}
	.ticks .end {
		left: auto !important;
		right: 0;
		transform: none;
	}
	@container (min-width: 44rem) {
		.wrap {
			--names: 15rem;
		}
		.names,
		.wrap:not(.crowded) .long {
			display: block;
		}
		.wrap:not(.crowded) .short {
			display: none;
		}
		.ticks .end {
			left: auto !important;
			right: 0;
		}
	}
</style>
