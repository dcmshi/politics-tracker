<!-- Bars that each add up to 100%, split into the same named parts. -->
<script module lang="ts">
	export interface SharePart {
		key: string;
		label: string;
		tone: 'mark' | 'dark' | 'grey' | 'light';
	}
	export interface ShareRow {
		label: string;
		note?: string;
		/** Any unit; the bar shows each as a part of their sum. */
		values: Record<string, number>;
	}
</script>

<script lang="ts">
	import * as fmt from '#lib/design/format.ts';
	import { roving } from './roving.ts';
	interface Props {
		parts: SharePart[];
		rows: ShareRow[];
		label: string;
		/** What is printed in the bars: each part's share, or its number. */
		print?: 'share' | 'number';
	}
	let { parts, rows, label, print = 'share' }: Props = $props();
	const tip = (r: ShareRow, p: SharePart) => `${p.label}: ${fmt.percent(share(r, p.key))}, ${fmt.number(r.values[p.key])}`;
	const share = (r: ShareRow, key: string) => {
		const total = parts.reduce((a, p) => a + r.values[p.key], 0);
		return total ? r.values[key] / total : 0;
	};
</script>

<ul>
	{#each parts as p (p.key)}<li><span class={['key', p.tone]}></span>{p.label}</li>{/each}
</ul>
<div role="group" aria-label={label} {@attach roving}>
	{#each rows as r, n (r.label)}
		<div class="row">
			<span>{r.label}{#if r.note}<small>{r.note}</small>{/if}</span>
			<span class="bar">
				{#each parts.filter((p) => share(r, p.key) > 0) as p, i (p.key)}
					<!-- svelte-ignore a11y_no_noninteractive_tabindex (arrow keys read each part) -->
					<!-- A part too thin to print its share is still in the table. -->
					<span role="img" tabindex={n === 0 && i === 0 ? 0 : -1} aria-label="{r.label}, {tip(r, p)}" data-tip={tip(r, p)} class={[p.tone, { 'tip-left': i > 0 }]} style:width="{share(r, p.key) * 100}%">{share(r, p.key) >= 0.1 ? (print === 'share' ? fmt.percent(share(r, p.key), 0) : fmt.number(r.values[p.key])) : ''}</span>
				{/each}
			</span>
		</div>
	{/each}
</div>

<style>
	ul {
		list-style: none;
		padding: 0;
		display: flex;
		flex-wrap: wrap;
		gap: var(--s1) var(--s4);
		font-size: var(--text-xs);
	}
	.key {
		display: inline-block;
		width: 11px;
		height: 11px;
		border-radius: 2px;
		margin-right: 0.4rem;
	}
	.row {
		display: grid;
		grid-template-columns: 6.5rem 1fr;
		gap: var(--s3);
		align-items: center;
		padding: 0.25rem 0;
		font-size: var(--text-sm);
		line-height: 1.25;
	}
	small {
		display: block;
		font-size: 0.75rem;
		color: var(--ink-2);
	}
	.bar {
		display: flex;
		gap: 2px;
		height: 1.6rem;
	}
	.bar span {
		display: grid;
		place-items: center;
		font-size: 0.75rem;
		font-weight: 600;
		border-radius: 2px;
	}
	.mark {
		background: var(--mark);
		color: var(--surface);
	}
	.dark {
		background: var(--pair-1);
		color: var(--surface);
	}
	.grey {
		background: var(--quiet);
		color: var(--ink);
	}
	.light {
		background: var(--surface-2);
		color: var(--ink);
		outline: 1px solid var(--axis);
		outline-offset: -1px;
	}
</style>
