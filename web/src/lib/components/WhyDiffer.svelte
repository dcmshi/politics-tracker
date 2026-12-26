<!-- Why a reader can meet another figure for the same subject: each way of counting it, with its amount. The one way the site explains this. -->
<script lang="ts">
	import { resolve } from '$app/paths';
	import { WAYS_OF_COUNTING } from '#lib/data/counting.ts';
	import type { CountedRow, Difference } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import Cited from './Cited.svelte';

	let { differences }: { differences: Difference[] } = $props();
	/** Shares differ where the subject is a part of the spending; otherwise the totals do. */
	const figure = (r: CountedRow) => (r.share === null ? fmt.cadCompact(r.amount) : `${fmt.percent(r.share, 0)}, or ${fmt.cadCompact(r.amount)}`);
	const signed = (v: number) => `${v > 0 ? '+' : ''}${fmt.cadCompact(v)}`;
	/** The other figures for the first subject, so a reader recognizes the one they saw. Not for several governments at once. */
	const others = $derived(
		new Set(differences.map((d) => d.level)).size === 1
			? ` (${differences[0].rows.filter((r) => !r.here).map((r) => (r.share === null ? fmt.cadCompact(r.amount) : fmt.percent(r.share, 0))).join(', ')})`
			: ''
	);
</script>

{#if differences.length}
	<details>
		<summary>Why other figures on this site differ{others}</summary>
		{#each differences as d (d.level + d.subject)}
			<p><strong>{d.subject}</strong></p>
			<ul>
				{#each d.rows as r (r.basis.label)}
					<li><b>{figure(r)}</b> in {r.period_label}: {r.basis.label}{#if r.here}{' '}(used here){/if}. {r.basis.definition}</li>
				{/each}
			</ul>
			{#if d.steps}
				<p>From {fmt.cadCompact(d.steps.from)} to {fmt.cadCompact(d.steps.to)}: {d.steps.parts.map((part) => `${part.label.toLowerCase()} ${signed(part.amount)}`).join(', ')}.{#if d.steps.note}{' '}{d.steps.note}{/if}</p>
			{/if}
			{#if d.why}<p><Cited text={d.why} source={d.source} /></p>{/if}
		{/each}
		<p><a href="{resolve('/about')}#{WAYS_OF_COUNTING}">Every way of counting, side by side</a></p>
	</details>
{/if}

<style>
	details {
		border-left: 3px solid var(--notice-edge);
		padding-left: var(--s3);
		font-size: var(--text-xs);
		color: var(--ink-2);
	}
	summary {
		cursor: pointer;
		font-weight: 550;
	}
	p {
		margin-top: var(--s2);
		max-width: 80ch;
	}
	ul {
		padding-left: 1.1rem;
	}
	li {
		max-width: 80ch;
	}
	strong,
	b {
		color: var(--ink);
	}
</style>
