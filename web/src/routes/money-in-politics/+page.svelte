<script lang="ts">
	import { resolve } from '$app/paths';
	import LinePanels from '#lib/charts/LinePanels.svelte';
	import RankedBarChart from '#lib/charts/RankedBarChart.svelte';
	import ShareBarsChart from '#lib/charts/ShareBarsChart.svelte';
	import StackedAreaChart from '#lib/charts/StackedAreaChart.svelte';
	import TimeSeriesChart from '#lib/charts/TimeSeriesChart.svelte';
	import Browse from '#lib/components/Browse.svelte';
	import DataTable, { type Column } from '#lib/components/DataTable.svelte';
	import PageShell from '#lib/components/PageShell.svelte';
	import Section from '#lib/components/Section.svelte';
	import { loadFile } from '#lib/data/load.ts';
	import type { AccessIssueRow, GiftSizeRow, RidingContributionsRow } from '#lib/data/types.ts';
	let { data } = $props();

	const sizes: Column<GiftSizeRow>[] = [
		{ key: 'party', label: 'Party' },
		{ key: 'up_to_200', label: '$200 or less', format: 'cad' },
		{ key: 'up_to_500', label: 'Above $200, to $500', format: 'cad' },
		{ key: 'up_to_1000', label: 'Above $500, to $1,000', format: 'cad' },
		{ key: 'above_1000', label: 'Above $1,000', format: 'cad' }
	];
	const ridings: Column<RidingContributionsRow>[] = [
		{ key: 'riding', label: 'Riding' },
		{ key: 'year', label: 'Year' },
		{ key: 'party', label: 'Party' },
		{ key: 'recipient', label: 'Received by', map: { riding_association: 'Riding association', candidate: 'Candidate' } },
		{ key: 'amount', label: 'Amount', format: 'cad' },
		{ key: 'contributions', label: 'Contributions listed', format: 'count' }
	];
	const missing: Column<AccessIssueRow>[] = [
		{ key: 'source', label: 'Source', wide: true },
		{ key: 'level', label: 'Government' },
		{ key: 'status', label: 'Status', map: { blocked: 'Blocked', partial: 'Partly here', 'not built': 'Not started' } },
		{ key: 'reason', label: 'What happened', wide: true }
	];
</script>

<PageShell
	title="Money in politics"
	intro="What people give to federal parties, candidates and riding associations, and what the public pays towards them. Contributions are private money. No donor is named here."
	result={data.result}
>
	{#snippet lead(d)}
		<RankedBarChart title="Contributions to each party" description="Money, and the value of goods and services, given to each registered federal party." data={d.party_ranking} />
	{/snippet}
	{#snippet children(d)}
		<Section title="Over the years" intro="The lines stop where the law on who may give changed. What came before and after cannot be compared.">
			<LinePanels title="Contributions to each party over the years" description="The larger parties on one scale, in dollars of each year. Election years stand out." data={d.parties_over_time} />
			<LinePanels
				title="Who receives contributions"
				description="Each kind of recipient by itself. They are not added up, because parties and riding associations pass money to each other."
				data={d.recipient_types}
			/>
		</Section>
		<Section title="Who gives" intro="Elections Canada says what kind of donor gave. It also names them; this site does not.">
			<StackedAreaChart title="Who gave to parties" description="Contributions to parties by kind of donor. Small gifts, which are reported as one total, are by people." data={d.donors_to_parties} opens="amount" />
			<StackedAreaChart title="Who gave to candidates and riding associations" description="Contributions to candidates, riding associations and contestants by kind of donor." data={d.donors_to_candidates} opens="amount" />
			<ShareBarsChart
				title="How large the gifts were"
				description="Share of each party’s contributions that came in gifts of each size{d.gift_sizes ? `, ${d.gift_sizes.period_label}` : ''}. Parties with 1% or more of all contributions."
				data={d.gift_sizes}
				parts={[
					{ key: 'up_to_200', label: '$200 or less', tone: 'light' },
					{ key: 'up_to_500', label: 'Above $200, to $500', tone: 'grey' },
					{ key: 'up_to_1000', label: 'Above $500, to $1,000', tone: 'dark' },
					{ key: 'above_1000', label: 'Above $1,000', tone: 'mark' }
				]}
				name={(r) => ({ label: r.party })}
				columns={sizes}
			/>
		</Section>
		<Section title="By riding">
			<RankedBarChart title="Riding associations that received most" description="Contributions to the local association of one party in one riding." data={d.top_ridings} />
			<Browse
				title="Contributions by riding and party"
				remote={d.record_lists.ridings ? { count: d.record_lists.ridings, load: () => loadFile({ sample: data.result.status === 'sample' }, 'politics_money/ridings') } : undefined}
				columns={ridings}
				searchLabel="Search riding, party or year"
			/>
		</Section>
		<Section title="What the public pays" intro="Three kinds of public support, each counted its own way. Do not add them to each other, or to contributions.">
			<LinePanels
				title="Election costs paid back and the allowance to parties"
				description="What Elections Canada paid to parties, candidates and riding associations. After an election, part of their costs is paid back."
				data={d.public_support}
			/>
			<TimeSeriesChart title="What the tax credit costs" description="Tax the federal government does not collect because people who give to a party or candidate get part of it back." data={d.tax_credit} />
			<LinePanels title="What Ontario pays its parties" description="Payments from Ontario’s election office to each party by name: allowances and election costs paid back." data={d.ontario_support} />
		</Section>
		<Section title="Lobbying">
			<RankedBarChart
				title="Active lobbying registrations in Ontario"
				description="Who the lobbyists work for. A registration says whom someone means to contact; it does not show that they met, or what came of it."
				data={d.lobbying}
			/>
		</Section>
		<Section title="What is missing" intro="This page says nothing about contributions in Ontario or Toronto, or about lobbying in Ottawa or Toronto, because these sources could not be had. Some wait for the publisher’s consent, others for a decision to fetch them another way.">
			<DataTable caption="What is missing" columns={missing} rows={d.missing} searchLabel="Search source or reason" />
			<p>Every other gap is listed on <a href={resolve('/about')}>About the data</a>.</p>
		</Section>
	{/snippet}
</PageShell>

<style>
	p {
		font-size: var(--text-sm);
	}
</style>
