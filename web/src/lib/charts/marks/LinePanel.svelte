<!--
	One small line chart in SVG, stretched to its box, with HTML labels so text keeps its size. Scales come
	from the parent, so panels can share them. Pointing at a panel, or using the arrow keys, reads one period.
-->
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
	/** A stretch of time to shade: records that are incomplete or not finished. */
	export interface Shade {
		from: string;
		to: string;
		label: string;
	}
</script>

<script lang="ts">
	import type { Grain } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import type { Scale } from '../scale.ts';
	import { pointAt, spaced, stopsOf } from '../series.ts';

	interface Props {
		lines: PanelLine[];
		/** First and last date on the axis. */
		from: string;
		to: string;
		y: Scale;
		grain: Grain;
		format: (v: number) => string;
		/** Values as read out for one period. Default: `format`. */
		exact?: (v: number) => string;
		label: string;
		height?: number;
		/** Print the line's name beside its newest value. */
		named?: boolean;
		shades?: Shade[];
		/** Periods marked on the axis; 2 is only the first and the last. */
		marks?: number;
		/** The period being read. Bind it to read several panels at once. */
		at?: string | null;
	}
	let { lines, from, to, y, grain, format, exact = format, label, height = 120, named = false, shades = [], marks = 2, at = $bindable(null) }: Props = $props();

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
	const strong = $derived(lines.filter((l) => l.strong));
	const newest = (l: PanelLine) => l.parts.flat().findLast((p) => p[1] !== null);
	/** Places where a line was cut, for a tick on the axis. */
	const cuts = $derived([...new Set(strong.flatMap((l) => l.parts.slice(1).map((p) => p[0]?.[0])))].filter((d) => d !== undefined));
	/** Newest values, nudged apart so their labels do not overlap. */
	const ends = $derived.by(() => {
		const list = strong
			.flatMap((l) => {
				const p = newest(l);
				return p ? [{ line: l, x: x(p[0]), value: p[1]!, at: y.at(p[1]!), text: y.at(p[1]!) }] : [];
			})
			.sort((a, b) => a.at - b.at);
		const gap = (16 / height) * 100;
		for (let i = 1; i < list.length; i++) list[i].text = Math.max(list[i].text, list[i - 1].text + gap);
		return list;
	});

	const dates = $derived(stopsOf(strong.map((l) => l.parts.flat()), grain));
	const ticks = $derived(marks > 2 ? spaced(dates, marks) : [from, to]);
	const valueAt = (l: PanelLine, date: string) => pointAt(l.parts.flat(), date, grain)?.[1] ?? null;
	/** A line whose year starts on another day says which year it means. */
	const nameAt = (l: PanelLine, date: string) => {
		const own = pointAt(l.parts.flat(), date, grain)?.[0] ?? date;
		return own === date ? l.label : `${l.label}, ${fmt.period(own, grain)}`;
	};
	const read = $derived(at && dates.includes(at) ? at : null);
	const readings = $derived(read ? strong.map((l) => ({ line: l, name: nameAt(l, read), value: valueAt(l, read), at: pointAt(l.parts.flat(), read, grain)?.[0] ?? read })) : []);
	const say = $derived((date: string) => `${fmt.period(date, grain)}: ${strong.map((l) => `${strong.length > 1 ? `${l.label} ` : ''}${valueAt(l, date) === null ? 'no figure' : exact(valueAt(l, date)!)}`).join(', ')}`);

	function point(event: PointerEvent & { currentTarget: HTMLElement }) {
		const box = event.currentTarget.getBoundingClientRect();
		const place = ((event.clientX - box.left) / box.width) * 100;
		at = dates.reduce((best, d) => (Math.abs(x(d) - place) < Math.abs(x(best) - place) ? d : best), dates[0]) ?? null;
	}
	function key(event: KeyboardEvent) {
		const now = read ? dates.indexOf(read) : dates.length - 1;
		const next = { ArrowRight: now + 1, ArrowUp: now + 1, ArrowLeft: now - 1, ArrowDown: now - 1, Home: 0, End: dates.length - 1 }[event.key];
		if (event.key === 'Escape') at = null;
		if (next === undefined) return;
		event.preventDefault();
		at = dates[Math.min(dates.length - 1, Math.max(0, next))];
	}
</script>

<div class={['panel', { named, reading: read }]}>
	<div class="plot" style:height="{height}px">
		{#each shades as s (s.from)}<div class="shade" style:left="{x(s.from)}%" style:right="{100 - x(s.to)}%"><span>{s.label}</span></div>{/each}
		{#each y.ticks as t (t)}<div class="grid" style:bottom="{y.at(t)}%"><span>{format(t)}</span></div>{/each}
		<svg viewBox="0 0 100 100" preserveAspectRatio="none" role="img" aria-label={label}>
			{#each cuts as c (c)}<line x1={x(c)} x2={x(c)} y1="0" y2="100" class="cut" />{/each}
			{#each ordered as l (l.key)}
				{#each l.parts as part, i (i)}<path d={path(part)} stroke={l.color} class={{ strong: l.strong }} />{/each}
			{/each}
		</svg>
		{#each ends as e (e.line.key)}
			<i style:left="{e.x}%" style:bottom="{e.at}%" style:background={e.line.color}></i>
			<b style:bottom="{e.text}%">{#if named}{e.line.label}{' '}{/if}{format(e.value)}</b>
		{/each}
		{#if read}
			<div class="hair" style:left="{x(read)}%"></div>
			{#each readings as r (r.line.key)}
				{#if r.value !== null}<i style:left="{x(r.at)}%" style:bottom="{y.at(r.value)}%" style:background={r.line.color}></i>{/if}
			{/each}
			<div class={['tip', { flip: x(read) > 50 }]} style:left="{x(read)}%">
				{fmt.period(read, grain)}
				{#each readings as r (r.line.key)}
					<span><u style:background={r.line.color}></u><strong>{r.value === null ? 'no figure' : exact(r.value)}</strong>{#if strong.length > 1}{' '}{r.name}{/if}</span>
				{/each}
			</div>
		{/if}
		<div
			class="reader"
			role="slider"
			tabindex="0"
			aria-label="{label.split('. ')[0]}: read one period at a time"
			aria-valuemin="0"
			aria-valuemax={Math.max(dates.length - 1, 0)}
			aria-valuenow={read ? dates.indexOf(read) : Math.max(dates.length - 1, 0)}
			aria-valuetext={dates.length ? say(read ?? dates[dates.length - 1]) : 'no figures'}
			onpointermove={point}
			onpointerdown={point}
			onpointerleave={() => (at = null)}
			onblur={() => (at = null)}
			onkeydown={key}
		></div>
	</div>
	<div class="ends">
		{#each ticks as t, i (t)}<span class={{ first: i === 0 && x(t) < 6, last: x(t) > 94 }} style:left="{x(t)}%">{fmt.period(t, grain)}</span>{/each}
	</div>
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
	.shade {
		position: absolute;
		inset-block: 0;
		background: color-mix(in srgb, var(--ink) 7%, transparent);
	}
	.shade span {
		position: absolute;
		inset: 0 0 auto;
		text-align: center;
		color: var(--ink-2);
	}
	i {
		position: absolute;
		width: 8px;
		height: 8px;
		margin: 0 0 -4px -4px;
		border-radius: 50%;
		box-shadow: 0 0 0 1.5px var(--surface);
	}
	b {
		position: absolute;
		left: calc(100% + 7px);
		margin-bottom: -0.65em;
		white-space: nowrap;
		font-weight: 600;
	}
	/* The whole panel is the target, so a finger or a pointer only has to be near a period. */
	.reader {
		position: absolute;
		inset: -0.4rem -0.4rem;
		touch-action: pan-y;
		border-radius: var(--radius);
	}
	.hair {
		position: absolute;
		inset-block: 0;
		border-left: 1px solid var(--axis);
	}
	.tip {
		position: absolute;
		z-index: 4;
		bottom: calc(100% - 0.9rem);
		margin-left: 8px;
		padding: 0.25rem 0.5rem;
		width: max-content;
		background: var(--surface);
		border: 1px solid var(--axis);
		border-radius: var(--radius);
		color: var(--ink-2);
		line-height: 1.35;
		pointer-events: none;
	}
	.tip.flip {
		margin-left: -8px;
		transform: translateX(-100%);
	}
	.tip span {
		display: block;
		white-space: nowrap;
	}
	.tip strong {
		color: var(--ink);
		font-variant-numeric: tabular-nums;
	}
	u {
		display: inline-block;
		width: 10px;
		height: 2.5px;
		margin-right: 0.35rem;
		vertical-align: 0.25em;
	}
	.ends {
		position: relative;
		height: 1.4em;
		color: var(--ink-2);
		margin: 3px var(--right) 0 var(--left);
	}
	.ends span {
		position: absolute;
		transform: translateX(-50%);
		white-space: nowrap;
	}
	.ends .first {
		transform: none;
	}
	.ends .last {
		transform: translateX(-100%);
	}
</style>
