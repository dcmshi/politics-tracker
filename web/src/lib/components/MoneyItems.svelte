<!-- Measures on public money: the result, each party's ballots on the votes that decided it, and the other votes folded away. -->
<script module lang="ts">
	import type { SharePart } from '#lib/charts/marks/ShareBars.svelte';
	/** Yes, no and the rest, wherever ballots are drawn. */
	export const BALLOT_PARTS: (SharePart & { key: 'yes' | 'no' | 'other' })[] = [
		{ key: 'yes', label: 'Yes', tone: 'mark' },
		{ key: 'no', label: 'No', tone: 'dark' },
		{ key: 'other', label: 'Paired, absent or abstained', tone: 'light' }
	];
</script>

<script lang="ts">
	import ShareBars from '#lib/charts/marks/ShareBars.svelte';
	import type { MoneyItem, MoneyVote, VotesLevelData } from '#lib/data/types.ts';
	import { voteDay, voteOrder } from '#lib/data/vote-days.ts';
	import * as fmt from '#lib/design/format.ts';
	import Browse from './Browse.svelte';
	import type { Column } from './DataTable.svelte';
	import SourceFooter from './SourceFooter.svelte';

	/** `items` are places in file.items. */
	let { file, items }: { file: VotesLevelData; items: number[] } = $props();
	const SHOWN = 10;
	type Dated = MoneyVote & { day: string | null; order: string | null };
	let all = $state(false);

	const kinds = $derived(new Map(file.kinds.map((k) => [k.kind, k.description])));
	const list = $derived(
		items.map((place) => {
			const item = file.items[place];
			const votes = item.votes.map((v) => file.votes[v]).map((v) => ({ ...v, day: voteDay(v), order: voteOrder(v) }));
			return { item, deciding: votes.filter((v) => v.decides), others: votes.filter((v) => !v.decides) };
		})
	);
	const shown = $derived(all ? list : list.slice(0, SHOWN));
	const tally = (v: MoneyVote) => (v.yeas === null || v.nays === null ? '' : ` ${v.yeas} to ${v.nays}`);
	const outcome = (item: MoneyItem, deciding: MoneyVote[]) => {
		const last = deciding.at(-1);
		return last ? `${last.result ?? 'Voted on'}${tally(last)}` : `${item.status ? `${item.status}. ` : ''}No recorded vote decided it`;
	};
	/** Stage names come from the publisher in different cases. */
	const stage = (v: Dated) => [fmt.capitalize(v.stage), ...(v.day ? [v.day] : [])].join(', ');
	const columns: Column<Dated>[] = [
		{ key: 'day', label: 'Date', sortKey: 'order', optional: true },
		{ key: 'subject', label: 'Vote', wide: true },
		{ key: 'result', label: 'Result' },
		{ key: 'yeas', label: 'Yes', format: 'count' },
		{ key: 'nays', label: 'No', format: 'count' },
		{ key: 'url', label: 'Record', format: 'link', optional: true }
	];
</script>

<div class="list">
	{#each shown as { item, deciding, others } (item.id)}
		<details>
			<summary>
				<strong>{item.title}</strong>{#if item.number && file.kinds.length && !item.title?.includes(item.number)}<span>{item.number}</span>{/if}
				<span class="outcome">{outcome(item, deciding)}</span>
			</summary>
			<div class="open">
				<p>
					{kinds.get(item.kind)}. {#if item.fiscal_year}For {item.fiscal_year}{#if item.fiscal_year_basis && item.fiscal_year_basis !== 'stated'}{' '}(year taken from: {item.fiscal_year_basis}){/if}.{:else}The record does not state its year.{/if}
					{#if item.sponsor}Brought in by {item.sponsor}.{/if}
					{#if item.status}Last published status: {item.status}.{/if}
				</p>
				{#each deciding as v (v.id)}
					<div class="vote">
						<p><strong>{stage(v)}</strong>: {v.result}{tally(v)}. {#if v.url}<a href={v.url} rel="external noopener">Official record</a>{/if}</p>
						{#if v.parties}
							<ShareBars
								print="number"
								parts={BALLOT_PARTS.filter((p) => p.key !== 'other' || v.parties!.some((r) => r.paired + r.absent + r.other))}
								rows={v.parties.map((r) => ({ label: r.party, values: { yes: r.yes, no: r.no, other: r.paired + r.absent + r.other } }))}
								label="Ballots by party. {v.parties.map((r) => `${r.party}: ${r.yes} yes, ${r.no} no`).join('; ')}."
							/>
						{:else}
							<p>Each member’s ballot is not loaded for this vote.</p>
						{/if}
					</div>
				{:else}
					<p>No recorded vote decided this measure: it may have passed on a voice vote, or not have come to one.</p>
				{/each}
				{#if others.length}
					<Browse title="Votes on amendments and procedure" data={{ rows: others, total_rows: others.length, sources: file.sources }} {columns} searchLabel="Search these votes" />
				{/if}
			</div>
		</details>
	{/each}
	{#if list.length > SHOWN}
		<button class="btn" onclick={() => (all = !all)}>{all ? `Show the newest ${SHOWN}` : `Show all ${list.length}`}</button>
	{/if}
	<SourceFooter sources={file.sources} />
</div>

<style>
	.list {
		background: var(--surface);
		border: 1px solid var(--rule);
		border-radius: var(--radius);
		padding: var(--s4);
		display: grid;
		grid-template-columns: minmax(0, 1fr);
	}
	details {
		border-bottom: 1px solid var(--rule);
		font-size: var(--text-sm);
	}
	summary {
		cursor: pointer;
		padding: var(--s3) 0;
	}
	summary strong {
		font-weight: 600;
	}
	summary span {
		color: var(--ink-2);
		margin-left: var(--s2);
	}
	summary .outcome {
		display: block;
		margin-left: 0;
	}
	.open {
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		gap: var(--s4);
		padding-bottom: var(--s4);
	}
	.vote {
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		gap: var(--s2);
		max-width: 44rem;
	}
	button {
		justify-self: start;
		margin: var(--s3) 0;
	}
</style>
