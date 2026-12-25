<!-- One member's ballots on public money, and the list of members to choose from: in order of name, never of votes. -->
<script lang="ts">
	import type { VotesLevelData } from '#lib/data/types.ts';
	import { voteDay, voteOrder } from '#lib/data/vote-days.ts';
	import * as fmt from '#lib/design/format.ts';
	import Browse from './Browse.svelte';
	import DataTable, { type Column } from './DataTable.svelte';
	import Segmented from './Segmented.svelte';

	interface Props {
		file: VotesLevelData;
		/** Name of the chosen member. */
		member: string | null;
		/** The address that chooses a member. */
		href: (member: string | null) => string;
	}
	let { file, member, href }: Props = $props();

	const WORD: Record<string, string> = { y: 'Yes', n: 'No', p: 'Paired', a: 'Absent', o: 'Other' };
	const deciding = $derived(file.votes.map((v) => v.decides));
	const count = (ballots: string, letter: string) => [...ballots].filter((b, i) => b === letter && deciding[i]).length;
	const members = $derived(
		file.members.map((m) => ({
			name: m.name,
			party: m.parties.join(', then ') || null,
			district: m.districts.at(-1) ?? null,
			yes: count(m.ballots, 'y'),
			no: count(m.ballots, 'n')
		}))
	);
	const chosen = $derived(file.members.find((m) => m.name === member));
	const tally = $derived(members.find((m) => m.name === member));

	let which = $state<'deciding' | 'all'>('deciding');
	const items = $derived(new Map(file.items.map((i) => [i.id, i])));
	const ballots = $derived(
		file.votes
			.flatMap((v, i) => {
				const letter = chosen?.ballots[i] ?? '.';
				if (letter === '.' || (which === 'deciding' && !v.decides)) return [];
				const item = items.get(v.item_id);
				return [{ ...v, year: item?.fiscal_year ?? null, day: voteDay(v), order: voteOrder(v), title: item?.title ?? v.subject, stage: fmt.capitalize(v.stage), ballot: WORD[letter] }];
			})
			.reverse()
	);
	const memberColumns: Column<(typeof members)[number]>[] = [
		{ key: 'name', label: 'Name', custom: true },
		{ key: 'party', label: 'Party that day', optional: true },
		{ key: 'district', label: 'Riding or ward', optional: true },
		{ key: 'yes', label: 'Yes on deciding votes', format: 'count' },
		{ key: 'no', label: 'No on deciding votes', format: 'count' }
	];
	const ballotColumns: Column<(typeof ballots)[number]>[] = [
		{ key: 'year', label: 'For year' },
		{ key: 'title', label: 'Measure', wide: true },
		{ key: 'stage', label: 'Vote on' },
		{ key: 'ballot', label: 'Their ballot' },
		{ key: 'result', label: 'Result' },
		{ key: 'day', label: 'Date', sortKey: 'order', optional: true },
		{ key: 'url', label: 'Record', format: 'link', optional: true }
	];
</script>

{#if chosen && tally}
	<div class="member">
		<h3>{chosen.name}</h3>
		<p>
			{[tally.party, tally.district].filter(Boolean).join(', ')}{#if tally.party || tally.district}.{/if} Voted yes on {tally.yes} and no on {tally.no} of the votes that decided a money measure.
			<a href={href(null)} data-sveltekit-reset={false}>Choose someone else</a>
		</p>
		<Segmented
			legend="Which votes"
			bind:value={which}
			options={[
				{ value: 'deciding', label: 'Votes that decided a measure' },
				{ value: 'all', label: 'With amendments and procedure' }
			]}
		/>
		<DataTable caption="Votes on public money by {chosen.name}" columns={ballotColumns} rows={ballots} sources={file.sources} pageSize={10} searchLabel="Search measure or year" />
	</div>
{:else if member}
	<p>{member} is not in the ballots loaded for this government. Choose a member below.</p>
{/if}
<Browse title="Members" data={{ rows: members, total_rows: members.length, sources: file.sources }} columns={memberColumns} searchLabel="Search name, party or riding">
	{#snippet cell(row)}<a href={href(row.name)} data-sveltekit-reset={false}>{row.name}</a>{/snippet}
</Browse>

<style>
	.member {
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		gap: var(--s3);
	}
	p {
		font-size: var(--text-sm);
		max-width: 80ch;
	}
</style>
