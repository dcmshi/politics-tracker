<!--
	Vertical columns drawn in HTML: percentages of the box, so they need no measuring and are
	in the page before any script runs. Values may be negative. Used by the balance,
	year-end and pay charts.
-->
<script module lang="ts">
	export interface ColumnMark {
		key: string;
		value: number;
		/** Printed under the axis. Empty for a column that goes unlabelled. */
		tick: string;
		/** Hover text. */
		tip: string;
		tone: 'mark' | 'plain';
		/** Not a full period: hatched. */
		partial?: boolean;
		/** Printed at the column's end. */
		label?: string;
	}
	/** A line across the plot at a value, or down it at a place on the horizontal axis. */
	export interface GuideLine {
		label: string;
		/** On the value axis. */
		value?: number;
		/** 0 to 100, along the horizontal axis. */
		at?: number;
		strong?: boolean;
	}
</script>

<script lang="ts">
	import { linear } from '../scale.ts';
	import { roving } from './roving.ts';

	interface Props {
		columns: ColumnMark[];
		format: (v: number) => string;
		/** Spoken description, stating the finding. */
		label: string;
		guides?: GuideLine[];
		height?: number;
		/** Fixes the top of the axis, so several plots share one scale. */
		max?: number;
		/** Columns touch: neighbouring bands of one measure. */
		joined?: boolean;
	}
	let { columns, format, label, guides = [], height = 220, max, joined = false }: Props = $props();

	const scale = $derived(
		linear(Math.min(0, ...columns.map((c) => c.value)), Math.max(max ?? 0, 0, ...columns.map((c) => c.value), ...guides.map((g) => g.value ?? 0)))
	);
	const width = $derived(100 / Math.max(columns.length, 1));
	const across = $derived(guides.filter((g) => g.value !== undefined));
	const down = $derived(guides.filter((g) => g.at !== undefined));
</script>

<div class="wrap" role="group" aria-label={label} {@attach roving}>
	<div class="plot" style:height="{height}px">
		{#each scale.ticks as t (t)}
			<div class={['grid', { zero: t === 0 }]} style:bottom="{scale.at(t)}%"><span>{format(t)}</span></div>
		{/each}
		<div class={['columns', { joined }]}>
			{#each columns as c, i (c.key)}
				<!-- svelte-ignore a11y_no_noninteractive_tabindex (arrow keys read each column) -->
				<div role="img" aria-label={c.tip} tabindex={i === columns.length - 1 ? 0 : -1} class={['slot', { 'tip-left': i > columns.length / 2 }]} data-tip={c.tip}>
					<div
						class={['bar', c.tone, { partial: c.partial, below: c.value < 0 }]}
						style:bottom="{Math.min(scale.at(0), scale.at(c.value))}%"
						style:height="{Math.abs(scale.at(c.value) - scale.at(0))}%"
					></div>
					{#if c.label}
						<span class={['value', { end: i > columns.length - 3 }]} style:bottom="calc({scale.at(c.value)}% {c.value < 0 ? '- 1.35em' : '+ 2px'})">{c.label}</span>
					{/if}
				</div>
			{/each}
		</div>
		{#each across as g (g.label)}
			<div class="across" style:bottom="{scale.at(g.value!)}%"><span>{g.label}</span></div>
		{/each}
		{#each down as g, i (i)}
			<div class={['down', { strong: g.strong, flip: g.at! > 50 }]} style:left="calc(var(--gutter) + (100% - var(--gutter)) * {g.at! / 100})">
				<span style:top="{i * 1.4}em">{g.label}</span>
			</div>
		{/each}
	</div>
	<div class="ticks">
		{#each columns as c, i (c.key)}{#if c.tick}<span class={{ end: i === columns.length - 1 && c.tick.length > 2 }} style:left="{(i + 0.5) * width}%">{c.tick}</span>{/if}{/each}
	</div>
</div>

<style>
	.wrap {
		--gutter: 3.25rem;
		font-size: 0.75rem;
		min-width: 0;
	}
	.plot {
		position: relative;
		margin-top: 1.25rem;
	}
	.grid {
		position: absolute;
		left: var(--gutter);
		right: 0;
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
		inset: 0 0 0 var(--gutter);
		display: flex;
	}
	.slot {
		position: relative;
		flex: 1 1 0;
		min-width: 0;
	}
	.bar {
		position: absolute;
		left: 12%;
		right: 12%;
		border-radius: 3px 3px 0 0;
		background: var(--fill);
	}
	.joined .bar {
		left: 0;
		right: 1px;
		border-radius: 0;
	}
	.bar.below {
		border-radius: 0 0 3px 3px;
	}
	.mark {
		--fill: var(--mark);
	}
	.plain {
		--fill: var(--pair-2);
	}
	.partial {
		background: repeating-linear-gradient(45deg, var(--fill) 0 3px, transparent 3px 6px);
	}
	.slot:hover .bar {
		filter: brightness(0.9);
	}
	.value {
		position: absolute;
		left: 50%;
		transform: translateX(-50%);
		white-space: nowrap;
		font-weight: 650;
		z-index: 1;
		padding: 0 2px;
		line-height: 1.2;
		background: var(--surface);
	}
	.value.end {
		left: auto;
		right: 0;
		transform: none;
	}
	.across {
		position: absolute;
		left: var(--gutter);
		right: 0;
		border-bottom: 1.5px dashed var(--ink);
		pointer-events: none;
	}
	.across span {
		position: absolute;
		left: 0;
		bottom: 2px;
		background: var(--surface);
		padding: 0 3px;
	}
	.down {
		position: absolute;
		top: -0.5rem;
		bottom: 0;
		border-left: 1.5px dashed var(--ink-2);
		pointer-events: none;
	}
	.down.strong {
		border-left: 2px solid var(--ink);
		transition: left 0.25s;
	}
	.down span {
		position: absolute;
		left: 4px;
		width: max-content;
		max-width: 11rem;
		line-height: 1.25;
		background: var(--surface);
		padding: 0 2px;
	}
	.down.flip span {
		left: auto;
		right: 4px;
	}
	.ticks {
		position: relative;
		height: 1.4em;
		margin: 4px 0 0 var(--gutter);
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
</style>
