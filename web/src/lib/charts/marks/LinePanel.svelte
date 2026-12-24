<!-- One small line chart in SVG, stretched to its box, with HTML labels so text keeps its size. Scales come from the parent, so panels can share them. -->
<script module lang="ts">
	import type { Point } from '#lib/data/types.ts';
	export interface PanelLine {
		key: string;
		label: string;
		color: string;
		/** Stretches between breaks: see breaks.ts. */
		parts: Point[][];
		/** Drawn on top, thicker, with its newest value printed. */
		strong: boolean;
	}
</script>

<script lang="ts">
	import type { Grain } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import type { Scale } from '../scale.ts';

	interface Props {
		lines: PanelLine[];
		/** First and last date on the axis. */
		from: string;
		to: string;
		y: Scale;
		grain: Grain;
		format: (v: number) => string;
		label: string;
		height?: number;
		/** Print the line's name beside its newest value. */
		named?: boolean;
	}
	let { lines, from, to, y, grain, format, label, height = 120, named = false }: Props = $props();

	const day = (iso: string) => Date.parse(`${iso}T00:00:00Z`);
	const x = $derived((iso: string) => ((day(iso) - day(from)) / Math.max(day(to) - day(from), 1)) * 100);
	const path = $derived((part: Point[]) => {
		let d = '';
		let pen = false;
		for (const [date, v] of part) {
			if (v === null) pen = false;
			else {
				d += `${pen ? 'L' : 'M'}${x(date).toFixed(2)},${(100 - y.at(v)).toFixed(2)}`;
				pen = true;
			}
		}
		return d;
	});
	const ordered = $derived([...lines].sort((a, b) => Number(a.strong) - Number(b.strong)));
	const newest = (l: PanelLine) => l.parts.flat().findLast((p) => p[1] !== null);
	/** Places where a line was cut, for a tick on the axis. */
	const cuts = $derived([...new Set(lines.filter((l) => l.strong).flatMap((l) => l.parts.slice(1).map((p) => p[0]?.[0])))].filter((d) => d !== undefined));
	/** Newest values, nudged apart so their labels do not overlap. */
	const ends = $derived.by(() => {
		const list = lines
			.filter((l) => l.strong)
			.flatMap((l) => {
				const p = newest(l);
				return p ? [{ line: l, x: x(p[0]), value: p[1]!, at: y.at(p[1]!), text: y.at(p[1]!) }] : [];
			})
			.sort((a, b) => a.at - b.at);
		const gap = (16 / height) * 100;
		for (let i = 1; i < list.length; i++) list[i].text = Math.max(list[i].text, list[i - 1].text + gap);
		return list;
	});
</script>

<div class={['panel', { named }]} role="img" aria-label={label}>
	<div class="plot" style:height="{height}px">
		{#each y.ticks as t (t)}<div class="grid" style:bottom="{y.at(t)}%"><span>{format(t)}</span></div>{/each}
		<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
			{#each cuts as c (c)}<line x1={x(c)} x2={x(c)} y1="0" y2="100" class="cut" />{/each}
			{#each ordered as l (l.key)}
				{#each l.parts as part, i (i)}<path d={path(part)} stroke={l.color} class={{ strong: l.strong }} />{/each}
			{/each}
		</svg>
		{#each ends as e (e.line.key)}
			<i style:left="{e.x}%" style:bottom="{e.at}%" style:background={e.line.color}></i>
			<b style:bottom="{e.text}%">{#if named}{e.line.label}{' '}{/if}{format(e.value)}</b>
		{/each}
	</div>
	<div class="ends"><span>{fmt.period(from, grain)}</span><span>{fmt.period(to, grain)}</span></div>
</div>

<style>
	.panel {
		--left: 2.6rem;
		--right: 3.1rem;
		font-size: 0.75rem;
		min-width: 0;
	}
	.named {
		--right: 6.5rem;
	}
	.plot {
		position: relative;
		margin: 0.6rem var(--right) 0 var(--left);
	}
	svg {
		position: absolute;
		inset: 0;
		width: 100%;
		height: 100%;
		overflow: visible;
	}
	path {
		fill: none;
		stroke-width: 1.25;
		vector-effect: non-scaling-stroke;
	}
	path.strong {
		stroke-width: 2.25;
	}
	.cut {
		stroke: var(--ink);
		stroke-width: 1;
		stroke-dasharray: 3 3;
		vector-effect: non-scaling-stroke;
	}
	.grid {
		position: absolute;
		inset-inline: 0;
		border-bottom: 1px solid var(--rule);
	}
	.grid span {
		position: absolute;
		right: calc(100% + 5px);
		bottom: -0.7em;
		color: var(--ink-2);
		white-space: nowrap;
	}
	i {
		position: absolute;
		width: 7px;
		height: 7px;
		margin: 0 0 -3.5px -3.5px;
		border-radius: 50%;
	}
	b {
		position: absolute;
		left: calc(100% + 7px);
		margin-bottom: -0.65em;
		white-space: nowrap;
		font-weight: 600;
	}
	.ends {
		display: flex;
		justify-content: space-between;
		color: var(--ink-2);
		margin: 3px var(--right) 0 var(--left);
	}
</style>
