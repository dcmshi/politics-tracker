<!--
	Named bars from zero, one under the other, in plain HTML: long names wrap, screen readers get a
	real list, and a bar with `href` is a link. Values below zero go to the left of the line.
-->
<script module lang="ts">
	export interface BarMark {
		label: string;
		value: number;
		/** The value as printed. */
		text: string;
		/** A second line under the name. */
		note?: string | null;
		/** Default: the accent. */
		color?: string;
		href?: string;
		/** Not part of the comparison: hatched. */
		apart?: boolean;
	}
</script>

<script lang="ts">
	interface Props {
		bars: BarMark[];
		/** Fixes the end of the axis, e.g. 1 for shares of a whole. */
		max?: number;
		/** Rows shown before the rest are asked for. */
		limit?: number;
	}
	let { bars, max = 0, limit = Infinity }: Props = $props();

	let all = $state(false);
	const shown = $derived(all ? bars : bars.slice(0, limit));
	const top = $derived(Math.max(max, ...bars.map((b) => b.value)));
	const low = $derived(Math.min(0, ...bars.map((b) => b.value)));
	const size = $derived((v: number) => (top - low ? (Math.abs(v) / (top - low)) * 100 : 0));
</script>

<ol>
	{#each shown as b, i (i)}
		<li title="{b.label}: {b.text}">
			<span class="label">
				{#if b.href}<a href={b.href} data-sveltekit-reset={false}>{b.label}</a>{:else}{b.label}{/if}
				{#if b.note}<span class="note">{b.note}</span>{/if}
			</span>
			<span class="track">
				{#if low < 0}<span class="before" style:width="{size(low)}%"><span class={['bar', 'below', { apart: b.apart }]} style:width="{b.value < 0 ? (b.value / low) * 100 : 0}%" style:--fill={b.color ?? 'var(--mark)'}></span></span>{/if}
				<span class={['bar', { apart: b.apart }]} style:width="{b.value > 0 ? size(b.value) : 0}%" style:--fill={b.color ?? 'var(--mark)'}></span>
				<span class="value">{b.text}</span>
			</span>
		</li>
	{/each}
</ol>
{#if bars.length > limit}
	<button class="btn" onclick={() => (all = !all)}>{all ? `Show the first ${limit}` : `Show all ${bars.length.toLocaleString('en-CA')}`}</button>
{/if}

<style>
	ol {
		list-style: none;
		padding: 0;
		display: grid;
		gap: var(--s2);
	}
	li {
		display: grid;
		grid-template-columns: minmax(8rem, 38%) 1fr;
		gap: var(--s3);
		align-items: center;
		font-size: var(--text-sm);
		line-height: 1.3;
	}
	/* The whole row can be clicked; the link itself is the name. */
	li:has(a) {
		position: relative;
	}
	li a::after {
		content: '';
		position: absolute;
		inset: calc(-0.5 * var(--s2)) 0;
	}
	li:has(a):hover {
		background: var(--surface-2);
	}
	.note {
		display: block;
		color: var(--ink-2);
		font-size: var(--text-xs);
	}
	.track {
		display: flex;
		align-items: center;
		border-left: 1px solid var(--axis);
		/* Room for the value after the longest bar. */
		padding-right: 4.9rem;
	}
	.track:has(.before) {
		border-left: 0;
	}
	.before {
		align-self: stretch;
		display: flex;
		align-items: center;
		justify-content: flex-end;
		flex-shrink: 0;
		border-right: 1px solid var(--axis);
	}
	.bar {
		background: var(--fill);
		height: 14px;
		min-width: 1px;
		flex-shrink: 0;
		border-radius: 0 4px 4px 0;
	}
	.bar.below {
		border-radius: 4px 0 0 4px;
	}
	.bar.apart {
		background: repeating-linear-gradient(45deg, var(--pair-2) 0 3px, transparent 3px 6px);
		outline: 1px solid var(--pair-2);
		outline-offset: -1px;
	}
	.value {
		white-space: nowrap;
		font-variant-numeric: tabular-nums;
		margin-left: var(--s2);
	}
	/* With a second line under the names, a narrow column of words would be taller than it is useful. */
	@media (max-width: 40rem) {
		li:has(.note) {
			grid-template-columns: 1fr;
			gap: 0.15rem;
		}
		ol:has(.note) {
			gap: var(--s3);
		}
	}
	button {
		justify-self: start;
		align-self: start;
	}
</style>
