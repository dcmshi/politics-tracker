<script lang="ts">
	import { resolve } from '$app/paths';
	import AgreementGrid from '#lib/charts/AgreementGrid.svelte';
	import ExpenseStrip from '#lib/charts/ExpenseStrip.svelte';
	import RankedBarChart from '#lib/charts/RankedBarChart.svelte';
	import ShareBarsChart from '#lib/charts/ShareBarsChart.svelte';
	import StackedAreaChart from '#lib/charts/StackedAreaChart.svelte';
	import TimeSeriesChart from '#lib/charts/TimeSeriesChart.svelte';
	import Browse from '#lib/components/Browse.svelte';
	import type { Column } from '#lib/components/DataTable.svelte';
	import Declarations from '#lib/components/Declarations.svelte';
	import LevelFilter from '#lib/components/LevelFilter.svelte';
	import MemberDetail from '#lib/components/MemberDetail.svelte';
	import OfficePurchases from '#lib/components/OfficePurchases.svelte';
	import PageShell from '#lib/components/PageShell.svelte';
	import Section from '#lib/components/Section.svelte';
	import { filterRows, levelsIn } from '#lib/data/levels.ts';
	import { loadFile } from '#lib/data/load.ts';
	import { Query, withQuery } from '#lib/data/query.svelte.ts';
	import { voteDay } from '#lib/data/vote-days.ts';
	import type {
		AttendanceRow,
		BillRow,
		CouncilExpenseRow,
		CouncilTermRow,
		DissentRow,
		Level,
		OfficialsExpenseRow,
		PayRateRow,
		PayRuleRow,
		PersonRow,
		ScorecardRow,
		TableData,
		VoteRow
	} from '#lib/data/types.ts';
	let { data } = $props();

	const query = new Query();
	const sample = $derived(data.result.status === 'sample');

	let level = $state<Level | 'all'>('all');

	const people: Column<PersonRow>[] = [
		{ key: 'name', label: 'Name (opens what they spent and declared)', custom: true },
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
	type DatedVote = VoteRow & { day: string | null };
	const dated = (table: TableData<VoteRow> | null, of: Level | 'all' = 'all'): TableData<DatedVote> | null =>
		table && { ...table, rows: (filterRows(table.rows, of) ?? []).map((v) => ({ ...v, day: voteDay({ date: v.vote_date, date_to: v.vote_date_to }) })) };
	const votes: Column<DatedVote>[] = [
		{ key: 'day', label: 'Date', sortKey: 'vote_date' },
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
		{ key: 'name', label: 'Name (opens their votes on money)', custom: true },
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
	const dissent: Column<DissentRow>[] = [
		{ key: 'period_label', label: 'Parliament' },
		{ key: 'level', label: 'Government', format: 'level' },
		{ key: 'vote_date', label: 'Date', format: 'date' },
		{ key: 'subject', label: 'Vote', wide: true },
		{ key: 'dissenters', label: 'Members against their party', format: 'count' },
		{ key: 'by_party', label: 'By party' },
		{ key: 'party_ballots', label: 'Party members voting', format: 'count' },
		{ key: 'url', label: 'Record', format: 'link' }
	];
	const councilTerms: Column<CouncilTermRow>[] = [
		{ key: 'term', label: 'Term' },
		{ key: 'votes', label: 'Votes', format: 'count' },
		{ key: 'unanimous', label: 'Unanimous', format: 'percent' },
		{ key: 'lopsided', label: 'Under a quarter against', format: 'percent' },
		{ key: 'divided', label: 'A quarter or more against', format: 'percent' }
	];
	const attendance: Column<AttendanceRow>[] = [
		{ key: 'name', label: 'Name' },
		{ key: 'term', label: 'Term' },
		{ key: 'council_sessions', label: 'Council sessions', format: 'count' },
		{ key: 'council_attended', label: 'Attended', format: 'count' },
		{ key: 'council_share', label: 'Share of council sessions', format: 'percent' },
		{ key: 'other_sessions', label: 'Committee sessions', format: 'count' },
		{ key: 'other_attended', label: 'Committee sessions attended', format: 'count' },
		{ key: 'other_share', label: 'Share of committee sessions', format: 'percent' }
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
	{#snippet lead(d)}
		<ExpenseStrip
			title="MPs’ expenses, one dot per member"
			description="Side to side is dollars; up and down only keeps dots apart. Ridings that are large or remote cost more to serve."
			data={d.expense_spread?.[0]}
			people={d.people?.rows ?? []}
		/>
	{/snippet}
	{#snippet children(d)}
		<Section title="Expenses">
			<StackedAreaChart
				title="MPs’ office expenses by type"
				description="All members of the House of Commons combined, by quarter. This leaves out members’ own pay."
				data={d.expenses_over_time}
			/>
			{#each d.expense_spread?.slice(1) ?? [] as group (group.role)}
				<ExpenseStrip
					title="{group.label}’ expenses, one dot per member"
					description="On its own scale: this group reports different things from the others."
					data={group}
					people={d.people?.rows ?? []}
				/>
			{/each}
			<OfficePurchases data={d} {sample} />
			<Browse title="Travel and hospitality of ministers and senior officials" data={d.officials_expenses} columns={officials} searchLabel="Search department" />
			<Browse title="Toronto council expenses" data={d.council_expenses} columns={councilExpenses} searchLabel="Search name or year" />
		</Section>
		<Section title="One MP or senator">
			<MemberDetail people={d.people?.rows ?? []} member={query.get('member')} choose={(member) => query.set({ member })} {sample} />
		</Section>
		<Section title="What they declare" intro="MPs and ministers have to make gifts, trips and possible conflicts of interest public. Doing so follows the rules; it is not a sign of wrongdoing.">
			<Declarations data={d} {sample} />
		</Section>
		<Section title="How they vote">
			<p>
				Budgets, supply and tax bills have a page of their own: <a href={resolve('/votes')}>votes on public money</a>. For money that went to each riding, see
				<a href={resolve('/ridings')}>grants by riding</a>.
			</p>
			<AgreementGrid
				title="How often parties vote the same way"
				description="Share of recorded votes where most of each party took the same side."
				data={d.party_agreement}
			/>
			<Browse title="Votes with the most members against their own party" data={d.dissent} columns={dissent} searchLabel="Search vote or party" />
			<ShareBarsChart
				title="How split Toronto council’s votes were"
				description="Council has no parties. Share of City Council votes in each term."
				data={d.council_division}
				parts={[
					{ key: 'unanimous', label: 'Unanimous', tone: 'mark' },
					{ key: 'lopsided', label: 'Under a quarter against', tone: 'grey' },
					{ key: 'divided', label: 'A quarter or more against', tone: 'dark' }
				]}
				name={(r) => ({ label: r.term, note: `${r.votes.toLocaleString('en-CA')} votes` })}
				columns={councilTerms}
			/>
			{#if d.attendance}
				<RankedBarChart
					title="How often council members came to council"
					description="The middle member’s share of the City Council sessions held while they were in office. Absence has many ordinary reasons, such as illness, leave or another meeting for the City at the same time."
					data={d.attendance.by_term}
				/>
				<Browse
					title="Attendance by member and term"
					remote={{ count: d.attendance.rows, load: () => loadFile({ sample: data.result.status === 'sample' }, 'politicians/attendance') }}
					columns={attendance}
					searchLabel="Search name or term"
				/>
			{/if}
		</Section>
		<Section title="Pay">
			<TimeSeriesChart
				title="Base pay of an MP over time"
				description="The same rate in today’s buying power and as paid at the time."
				data={d.mp_pay_history}
			/>
			<Browse title="Pay rates by role" data={d.pay_rates} columns={payRates} searchLabel="Search role" />
			<Browse title="How Ontario sets pay" data={d.ontario_pay_rules} columns={payRules} searchLabel="Search position" />
		</Section>
		<Section title="Records" intro="The filter applies to all four lists. Lists of people are in order of name, not of dollars.">
			{#snippet filters()}<LevelFilter bind:value={level} levels={levelsIn(d.people?.rows)} />{/snippet}
			<Browse title="Pay and expenses" data={d.people} rows={filterRows(d.people?.rows, level)} columns={people} searchLabel="Search name, riding or ward">
				{#snippet cell(row)}{#if row.file}<a href="{query.href({ member: row.file })}#one-mp-or-senator">{row.name}</a>{:else}{row.name}{/if}{/snippet}
			</Browse>
			<Browse title="Voting records" data={d.scorecards} rows={filterRows(d.scorecards?.rows, level)} columns={scorecards} searchLabel="Search name or party">
				{#snippet cell(row)}<a href={withQuery(resolve('/votes'), { gov: row.level, member: row.name })}>{row.name}</a>{/snippet}
			</Browse>
			<Browse title="Votes" data={dated(d.votes)} rows={dated(d.votes, level)?.rows} columns={votes} searchLabel="Search subject or bill" />
			<Browse title="Bills" data={d.bills} rows={filterRows(d.bills?.rows, level)} columns={billColumns} searchLabel="Search bill, title or sponsor" />
		</Section>
	{/snippet}
</PageShell>
