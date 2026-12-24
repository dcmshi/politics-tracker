<!-- How often each pair of parties' majorities voted the same way. The figure is printed in every cell; the shade repeats it. -->
<script lang="ts">
	import type { Column } from '#lib/components/DataTable.svelte';
	import Segmented from '#lib/components/Segmented.svelte';
	import { LEVELS } from '#lib/data/levels.ts';
	import type { PartyAgreementData } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import ChartFrame from './ChartFrame.svelte';

	let { title, description, data }: { title: string; description: string; data: PartyAgreementData[] | null | undefined } = $props();
	const name = (g: PartyAgreementData) => `${LEVELS[g.level].label}, ${g.period_label}`;
	let chosen = $state('');
	const grid = $derived(data?.find((g) => name(g) === chosen) ?? data?.[0]);
	const pairs = $derived(new Map((grid?.pairs ?? []).map((p) => [`${p.a}|${p.b}`, p])));
	const full = $derived(new Map((grid?.parties ?? []).map((p) => [p.key, p.name])));
	const rows = $derived((grid?.pairs ?? []).filter((p) => p.a < p.b).map((p) => ({ a: full.get(p.a)!, b: full.get(p.b)!, share: p.share, votes: p.votes })));
	const columns: Column<(typeof rows)[number]>[] = [
		{ key: 'a', label: 'Party' },
		{ key: 'b', label: 'Other party' },
		{ key: 'share', label: 'Voted the same way', format: 'percent' },
		{ key: 'votes', label: 'Votes compared', format: 'count' }
	];
</script>

<ChartFrame {title} description="{description}{grid ? ` ${name(grid)}: ${fmt.number(grid.votes)} recorded votes.` : ''}" block={grid} empty={!rows.length} table={{ columns, rows }}>
	{#snippet controls()}
		{#if data && data.length > 1}
			<Segmented legend="Parliament" bind:value={() => name(grid!), (v) => (chosen = v)} options={data.map((g) => ({ value: name(g), label: name(g) }))} />
		{/if}
	{/snippet}
	<table>
		<thead>
			<tr><td></td>{#each grid!.parties as p (p.key)}<th scope="col"><abbr title={p.name}>{p.short}</abbr></th>{/each}</tr>
		</thead>
		<tbody>
			{#each grid!.parties as a (a.key)}
				<tr>
					<th scope="row"><abbr title={a.name}>{a.short}</abbr></th>
					{#each grid!.parties as b (b.key)}
						{const p = $derived(pairs.get(`${a.key}|${b.key}`))}
						{#if a.key === b.key}
							<td class="self" aria-label="Same party"></td>
						{:else}
							<!-- At most half accent, so the figure stays readable in both themes. -->
							<td style:--share="{(p?.share ?? 0) * 50}%" title={p ? `${fmt.number(p.votes)} votes compared` : undefined}>{p ? fmt.percent(p.share, 0) : fmt.NO_VALUE}</td>
						{/if}
					{/each}
				</tr>
			{/each}
		</tbody>
	</table>
</ChartFrame>

<style>
	table {
		border-collapse: separate;
		border-spacing: 2px;
		table-layout: fixed;
		width: 100%;
		max-width: 38rem;
		font-size: var(--text-sm);
	}
	th {
		font-weight: 600;
		font-size: var(--text-xs);
		text-align: center;
		padding: 0.2rem;
	}
	th[scope='row'] {
		text-align: right;
	}
	abbr {
		text-decoration: none;
	}
	tbody td {
		text-align: center;
		padding: 0.7rem 0.1rem;
		border-radius: 2px;
		font-variant-numeric: tabular-nums;
		background: color-mix(in oklab, var(--mark) var(--share), var(--surface));
	}
	tbody td.self {
		background: var(--surface-2);
	}
</style>
