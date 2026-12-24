<script lang="ts">
	import StackedAreaChart from '#lib/charts/StackedAreaChart.svelte';
	import DataTable, { type Column } from '#lib/components/DataTable.svelte';
	import LevelFilter from '#lib/components/LevelFilter.svelte';
	import PageShell from '#lib/components/PageShell.svelte';
	import Section from '#lib/components/Section.svelte';
	import StatRow from '#lib/components/StatRow.svelte';
	import type { Level, PersonRow, ScorecardRow, VoteRow } from '#lib/data/types.ts';
	let { data } = $props();

	let level = $state<Level | 'all'>('all');
	const pick = <R extends { level: Level }>(rows: R[] | undefined, l: Level | 'all') =>
		l === 'all' ? rows : rows?.filter((r) => r.level === l);

	const people: Column<PersonRow>[] = [
		{ key: 'name', label: 'Name' },
		{ key: 'level', label: 'Government', format: 'level' },
		{
			key: 'role',
			label: 'Role',
			map: { mp: 'MP', minister: 'Minister', mpp: 'MPP', councillor: 'Councillor', mayor: 'Mayor', senator: 'Senator' }
		},
		{ key: 'party', label: 'Party' },
		{ key: 'district', label: 'Riding or ward' },
		{ key: 'period_label', label: 'Period' },
		{ key: 'pay', label: 'Own pay', format: 'cad' },
		{ key: 'total_expenses', label: 'Total expenses', format: 'cad' },
		{ key: 'staff_salaries', label: 'Staff salaries', format: 'cad' },
		{ key: 'travel', label: 'Travel', format: 'cad' },
		{ key: 'hospitality', label: 'Hospitality', format: 'cad' },
		{ key: 'contracts', label: 'Contracts', format: 'cad' },
		{ key: 'office_other', label: 'Office and other', format: 'cad' }
	];
	const votes: Column<VoteRow>[] = [
		{ key: 'vote_date', label: 'Date', format: 'date' },
		{ key: 'level', label: 'Government', format: 'level' },
		{ key: 'body', label: 'Body' },
		{ key: 'subject', label: 'Subject', wide: true },
		{ key: 'bill_number', label: 'Bill' },
		{ key: 'is_spending', label: 'Spending vote', format: 'yes_no' },
		{ key: 'yeas', label: 'Yes', format: 'count' },
		{ key: 'nays', label: 'No', format: 'count' },
		{ key: 'result', label: 'Result' },
		{ key: 'url', label: 'Record', format: 'link' }
	];
	const scorecards: Column<ScorecardRow>[] = [
		{ key: 'name', label: 'Name' },
		{ key: 'level', label: 'Government', format: 'level' },
		{ key: 'party', label: 'Party' },
		{ key: 'eligible_votes', label: 'Votes held', format: 'count' },
		{ key: 'participation', label: 'Took part', format: 'percent' },
		{ key: 'party_agreement', label: 'Voted with party', format: 'percent' },
		{ key: 'spending_yes', label: 'Yes on spending', format: 'count' },
		{ key: 'spending_no', label: 'No on spending', format: 'count' }
	];
</script>

<PageShell
	title="Politicians"
	intro="What elected members are paid, what their offices spend, and how they vote. Most office spending is staff pay, set by budgets that every member receives."
	result={data.result}
>
	{#snippet children(d)}
		<StatRow stats={d.stats} />
		<StackedAreaChart
			title="Office expenses by type"
			description="All members combined, by quarter. This leaves out members’ own pay."
			data={d.expenses_over_time}
		/>
		<Section title="Members and votes" intro="The filter applies to all three tables below.">
			{#snippet filters()}<LevelFilter bind:value={level} />{/snippet}
			<div>
				<h3>Pay and expenses</h3>
				<DataTable
					caption="Pay and expenses by member"
					columns={people}
					rows={pick(d.people?.rows, level)}
					totalRows={d.people?.total_rows}
					sources={d.people?.sources}
					searchLabel="Search name, riding or ward"
				/>
			</div>
			<div>
				<h3>Voting records</h3>
				<DataTable
					caption="Voting record by member"
					columns={scorecards}
					rows={pick(d.scorecards?.rows, level)}
					totalRows={d.scorecards?.total_rows}
					sources={d.scorecards?.sources}
					searchLabel="Search name or party"
				/>
			</div>
			<div>
				<h3>Votes</h3>
				<DataTable
					caption="Votes"
					columns={votes}
					rows={pick(d.votes?.rows, level)}
					totalRows={d.votes?.total_rows}
					sources={d.votes?.sources}
					searchLabel="Search subject or bill"
				/>
			</div>
		</Section>
	{/snippet}
</PageShell>

<style>
	h3 {
		margin-bottom: var(--s3);
	}
</style>
