<script lang="ts">
	import ShareBarsChart from '#lib/charts/ShareBarsChart.svelte';
	import EmptyState from '#lib/components/EmptyState.svelte';
	import LevelFilter from '#lib/components/LevelFilter.svelte';
	import MemberVotes from '#lib/components/MemberVotes.svelte';
	import MoneyItems, { BALLOT_PARTS } from '#lib/components/MoneyItems.svelte';
	import PageShell from '#lib/components/PageShell.svelte';
	import Section from '#lib/components/Section.svelte';
	import Select from '#lib/components/Select.svelte';
	import { levelsIn } from '#lib/data/levels.ts';
	import { loadFile } from '#lib/data/load.ts';
	import { Query } from '#lib/data/query.svelte.ts';
	import type { VotesLevelData } from '#lib/data/types.ts';
	let { data } = $props();
	const query = new Query();

	const levels = $derived(data.result.data?.levels ?? []);
	const chosen = $derived(levels.find((l) => l.level === query.get('gov')) ?? levels[0]);
	/** A link may name the period itself or a fiscal year inside it. */
	const period = $derived.by(() => {
		const asked = query.get('period');
		const periods = chosen?.periods ?? [];
		return periods.find((p) => p.key === asked) ?? periods.find((p) => asked && p.years.includes(asked)) ?? periods[0];
	});

	let file = $state.raw<VotesLevelData | string | null>(null);
	$effect(() => {
		if (!chosen || !query.live) return;
		let stale = false;
		file = null;
		void loadFile({ sample: data.result.status === 'sample' }, 'votes/*', chosen.level).then((found) => {
			if (!stale) file = found;
		});
		return () => {
			stale = true;
		};
	});
</script>

{#snippet choices()}
	<LevelFilter all={false} levels={levelsIn(levels)} bind:value={() => chosen?.level ?? 'all', (v) => query.set({ gov: v, period: null, member: null })} />
	{#if chosen && period}
		<Select label="Period" bind:value={() => period.key, (v) => query.set({ period: v })} options={chosen.periods.map((p) => ({ value: p.key, label: p.label }))} />
	{/if}
{/snippet}

<PageShell
	title="Votes on public money"
	intro="The bills, motions and council items that raise or spend money, how each party voted on them, and how each member did."
	result={data.result}
>
	{#snippet lead()}
		{#if period?.by_party}
			<ShareBarsChart
				title="Votes that decided a money measure"
				description="Every ballot on those votes in {period.label}, by party. Votes on amendments are left out."
				data={period.by_party}
				parts={BALLOT_PARTS.filter((p) => p.key !== 'other' || period.by_party?.rows.some((r) => r.other))}
				name={(r) => ({ label: r.party, note: `${(r.yes + r.no + r.other).toLocaleString('en-CA')} ballots` })}
				columns={[{ key: 'party', label: 'Party' }, ...BALLOT_PARTS.map((p) => ({ key: p.key, label: p.label, format: 'count' as const }))]}
				controls={choices}
			/>
		{:else if period}
			<div class="choices">{@render choices()}</div>
			<p>
				{period.deciding.toLocaleString('en-CA')} votes decided a money measure in {period.label}, but how each member and party voted is not loaded for that time. Results and totals are below.
			</p>
		{:else}
			<EmptyState kind="missing" />
		{/if}
	{/snippet}
	{#snippet children()}
		{#if chosen && period}
			<Section title="Bills and motions" intro="{period.label}. Votes that decide a measure come first; votes on amendments and procedure are folded away under each.">
				<ul>
					{#each chosen.cautions as c (c)}<li>{c}</li>{/each}
				</ul>
				{#if typeof file === 'string'}
					<p role="alert">The list did not load: {file}. Try reloading the page.</p>
				{:else if file && file.level === chosen.level}
					<MoneyItems {file} items={period.items} />
				{:else}
					<p role="status">Loading the list…</p>
				{/if}
			</Section>
			<Section title="How a member voted" intro="In order of name. Voting yes or no on money does not make a member responsible for how it was spent.">
				{#if file && typeof file !== 'string' && file.level === chosen.level}
					<MemberVotes {file} member={query.get('member')} href={(member) => query.href({ gov: chosen.level, member })} />
				{/if}
			</Section>
		{/if}
	{/snippet}
</PageShell>

<style>
	.choices {
		display: flex;
		flex-wrap: wrap;
		gap: var(--s2) var(--s4);
	}
	p,
	ul {
		font-size: var(--text-sm);
		max-width: 80ch;
	}
	ul {
		padding-left: 1.2rem;
		color: var(--ink-2);
	}
</style>
