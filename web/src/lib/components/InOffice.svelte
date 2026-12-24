<!--
	Who was responsible in one year: the government of the day and, for one organization, its
	minister. Never who voted for the money: that is another question, on another page.
-->
<script lang="ts">
	import { leaderName, standing } from '#lib/data/governments.ts';
	import type { ExploreYearSummary, Minister } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';

	interface Props {
		year: ExploreYearSummary;
		/** Leave out where no single organization is shown. */
		ministers?: Minister[];
		/** Why this government has no ministers at all, when that is so. */
		noMinisters?: string;
	}
	let { year, ministers, noMinisters }: Props = $props();

	/** Only the part of a time in office that falls inside the year needs a date. */
	const when = (g: { start_date: string; end_date: string | null }) => {
		const from = g.start_date > year.start_date ? `from ${fmt.date(g.start_date)}` : '';
		const to = g.end_date && g.end_date < year.end_date ? `to ${fmt.date(g.end_date)}` : '';
		return [from, to].filter(Boolean).join(' ');
	};
</script>

<dl>
	<div>
		<dt>Government of the day</dt>
		{#each year.governments as g (g.start_date)}
			<dd>
				{g.leader_title}{' '}<strong>{leaderName(g)}</strong>{#if g.party}, {g.party}{/if}{#if standing(g)}{' '}{standing(g)}{/if}{#if when(g)}, {when(g)}{/if}
			</dd>
		{:else}
			<dd>Not loaded for this year.</dd>
		{/each}
	</div>
	{#if ministers}
		<div>
			<dt>Responsible minister</dt>
			{#each ministers as m, i (i)}
				<dd>
					<strong>{m.name}</strong>{#if m.party}, {m.party}{/if}{#if when(m)}, {when(m)}{/if}
					<small>{m.title}{#if m.link === 'portfolio'}{' '}(via portfolio: the organization reports to Parliament through this minister){/if}</small>
				</dd>
			{:else}
				<dd>{noMinisters ?? 'No minister named by the source.'}</dd>
			{/each}
		</div>
	{/if}
</dl>

<style>
	dl {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(min(17rem, 100%), 1fr));
		gap: var(--s3) var(--s5);
		font-size: var(--text-sm);
	}
	dt {
		font-size: var(--text-xs);
		color: var(--ink-2);
	}
	strong {
		font-weight: 600;
	}
	small {
		display: block;
		color: var(--ink-2);
		font-size: var(--text-xs);
	}
</style>
