<script lang="ts">
	import StackedAreaChart from '#lib/charts/StackedAreaChart.svelte';
	import TimeSeriesChart from '#lib/charts/TimeSeriesChart.svelte';
	import DataTable, { type Column } from '#lib/components/DataTable.svelte';
	import LevelFilter from '#lib/components/LevelFilter.svelte';
	import Notes from '#lib/components/Notes.svelte';
	import PageShell from '#lib/components/PageShell.svelte';
	import Section from '#lib/components/Section.svelte';
	import StatRow from '#lib/components/StatRow.svelte';
	import type { BillRow, CouncilExpenseRow, Level, OfficialsExpenseRow, PayRateRow, PayRuleRow, PersonRow, ScorecardRow, VoteRow } from '#lib/data/types.ts';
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
		{ key: 'period_label', label: 'Period' },
		{ key: 'eligible_votes', label: 'Votes held', format: 'count' },
		{ key: 'participation', label: 'Took part', format: 'percent' },
		{ key: 'party_agreement', label: 'Voted with party', format: 'percent' },
		{ key: 'majority_agreement', label: 'Voted with winning side', format: 'percent' },
		{ key: 'spending_yes', label: 'Yes on spending', format: 'count' },
		{ key: 'spending_no', label: 'No on spending', format: 'count' }
	];
	const payRates: Column<PayRateRow>[] = [
		{ key: 'role', label: 'Role', wide: true },
		{ key: 'level', label: 'Government', format: 'level' },
		{ key: 'annual_salary', label: 'Yearly rate', format: 'cad' },
		{ key: 'effective_date', label: 'In effect from', format: 'date' },
		{ key: 'note', label: 'Note', wide: true },
		{ key: 'url', label: 'Source', format: 'link' }
	];
	const billColumns: Column<BillRow>[] = [
		{ key: 'latest_date', label: 'Last step', format: 'date' },
		{ key: 'level', label: 'Government', format: 'level' },
		{ key: 'number', label: 'Bill' },
		{ key: 'title', label: 'Title', wide: true },
		{
			key: 'outcome',
			label: 'Outcome',
			map: {
				became_law: 'Became law',
				rejected: 'Rejected or withdrawn',
				in_progress: 'Still before the house',
				ended_with_session: 'Ended with the session'
			}
		},
		{ key: 'status', label: 'Last published stage', wide: true },
		{ key: 'bill_type', label: 'Type' },
		{ key: 'sponsor', label: 'Sponsor' },
		{ key: 'session', label: 'Session' }
	];
	const payRules: Column<PayRuleRow>[] = [
		{ key: 'position', label: 'Position', wide: true },
		{ key: 'kind', label: 'Kind', map: { base: 'Base pay', additional: 'On top of base pay' } },
		{ key: 'percent', label: 'Percentage', format: 'percent' },
		{ key: 'percent_of', label: 'Of', wide: true },
		{ key: 'section', label: 'Section of the law', wide: true },
		{ key: 'url', label: 'Law', format: 'link' }
	];
	const councilExpenses: Column<CouncilExpenseRow>[] = [
		{ key: 'name', label: 'Name' },
		{ key: 'district', label: 'Ward' },
		{ key: 'period_label', label: 'Period', sortKey: 'year' },
		{ key: 'category', label: 'Type', map: { travel: 'Business travel', office: 'Office expenses' } },
		{ key: 'amount', label: 'Amount', format: 'cad' }
	];
	const officials: Column<OfficialsExpenseRow>[] = [
		{ key: 'fiscal_year', label: 'Year' },
		{ key: 'organization', label: 'Department', wide: true },
		{ key: 'role', label: 'Role', map: { minister: 'Minister', official: 'Senior official', staff: 'Minister’s staff', mp: 'MP or parliamentary secretary', other: 'Other' } },
		{ key: 'travel', label: 'Travel', format: 'cad' },
		{ key: 'hospitality', label: 'Hospitality', format: 'cad' },
		{ key: 'claims', label: 'Claims', format: 'count' }
	];
</script>

<PageShell
	title="Politicians"
	intro="What members and senators are paid, what they spend, and how they vote. Most of an MP’s office spending is staff pay, set by budgets that every member receives."
	result={data.result}
>
	{#snippet children(d)}
		<StatRow stats={d.stats} />
		<Notes notes={d.notes} />
		<StackedAreaChart
			title="MPs’ office expenses by type"
			description="All members of the House of Commons combined, by quarter. This leaves out members’ own pay."
			data={d.expenses_over_time}
		/>
		<Section title="Members and votes" intro="The filter applies to all four tables below.">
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
			<div>
				<h3>Bills</h3>
				<DataTable
					caption="Bills"
					columns={billColumns}
					rows={pick(d.bills?.rows, level)}
					totalRows={d.bills?.total_rows}
					sources={d.bills?.sources}
					searchLabel="Search bill, title or sponsor"
				/>
			</div>
		</Section>
		<Section title="Pay rates">
			<TimeSeriesChart
				title="Base pay of an MP over time"
				description="The same rate in today’s buying power and as paid at the time."
				data={d.mp_pay_history}
			/>
			<DataTable
				caption="Pay rates by role"
				columns={payRates}
				rows={d.pay_rates?.rows}
				totalRows={d.pay_rates?.total_rows}
				sources={d.pay_rates?.sources}
				searchLabel="Search role"
			/>
			<div>
				<h3>How Ontario sets pay</h3>
				<DataTable
					caption="Ontario pay rules"
					columns={payRules}
					rows={d.ontario_pay_rules?.rows}
					totalRows={d.ontario_pay_rules?.total_rows}
					sources={d.ontario_pay_rules?.sources}
					searchLabel="Search position"
				/>
			</div>
		</Section>
		<Section title="Toronto council expenses">
			<DataTable
				caption="Toronto council expenses"
				columns={councilExpenses}
				rows={d.council_expenses?.rows}
				totalRows={d.council_expenses?.total_rows}
				sources={d.council_expenses?.sources}
				searchLabel="Search name or year"
			/>
		</Section>
		<Section title="Ministers and senior officials: travel and hospitality">
			<DataTable
				caption="Travel and hospitality by federal department"
				columns={officials}
				rows={d.officials_expenses?.rows}
				totalRows={d.officials_expenses?.total_rows}
				sources={d.officials_expenses?.sources}
				searchLabel="Search department"
			/>
		</Section>
	{/snippet}
</PageShell>

<style>
	h3 {
		margin-bottom: var(--s3);
	}
</style>
