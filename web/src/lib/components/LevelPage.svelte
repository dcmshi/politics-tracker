<!-- Layout shared by the Federal, Ontario and Toronto pages. -->
<script lang="ts">
	import BudgetVsActualBars from '#lib/charts/BudgetVsActualBars.svelte';
	import RankedBarChart from '#lib/charts/RankedBarChart.svelte';
	import StackedAreaChart from '#lib/charts/StackedAreaChart.svelte';
	import TimeSeriesChart from '#lib/charts/TimeSeriesChart.svelte';
	import Treemap from '#lib/charts/Treemap.svelte';
	import { ELECTIONS } from '#lib/data/events.ts';
	import type { LoadResult } from '#lib/data/load.ts';
	import { SECTOR_LABEL } from '#lib/data/sectors.ts';
	import type { AccountRow, Level, LevelPageData, PayeeRow, ProgramRow } from '#lib/data/types.ts';
	import DataTable, { type Column } from './DataTable.svelte';
	import Notes from './Notes.svelte';
	import PageShell from './PageShell.svelte';
	import PublicSalaries from './PublicSalaries.svelte';
	import Section from './Section.svelte';
	import StatRow from './StatRow.svelte';

	interface Props {
		level: Level;
		title: string;
		intro: string;
		/** "Departments", "Ministries" or "City divisions". */
		bodies: string;
		timelineNote: string;
		result: LoadResult<LevelPageData>;
	}
	let { level, title, intro, bodies, timelineNote, result }: Props = $props();

	const columns: Column<ProgramRow>[] = [
		{ key: 'organization', label: 'Organization', wide: true },
		{ key: 'program', label: 'Program', wide: true },
		{ key: 'sector', label: 'Sector', map: SECTOR_LABEL },
		{ key: 'fiscal_year', label: 'Year' },
		{ key: 'budget', label: 'Budget', format: 'cad_compact' },
		{ key: 'actual', label: 'Actual', format: 'cad_compact' },
		{ key: 'variance', label: 'Difference', format: 'percent' }
	];
	const accountColumns: Column<AccountRow>[] = $derived([
		{ key: 'fiscal_year', label: 'Year' },
		{ key: 'organization', label: level === 'toronto' ? 'Service' : 'Ministry', wide: true },
		...(level === 'toronto' ? [{ key: 'program', label: 'Group' } as const] : []),
		{ key: 'sector', label: 'Sector', map: SECTOR_LABEL },
		{ key: 'actual', label: 'Spent', format: 'cad' }
	]);
	const payeeColumns: Column<PayeeRow>[] = [
		{ key: 'payee', label: 'Paid to', wide: true },
		{ key: 'organization', label: 'Paid by', wide: true },
		{ key: 'payment_type', label: 'Kind', map: { vendor: 'Supplier', transfer: 'Transfer', other: 'Other' } },
		{ key: 'amount', label: 'Amount', format: 'cad' }
	];
</script>

<PageShell {title} {intro} {level} {result}>
	{#snippet children(d)}
		<StatRow stats={d.stats} />
		<Notes notes={d.notes} />
		<TimeSeriesChart
			title={level === 'toronto' ? 'Approved budgets over time' : 'Total spending over time'}
			description="{timelineNote} Dotted lines mark elections."
			data={d.spending_timeline}
			events={ELECTIONS[level]}
		/>
		{#if d.annual_accounts}
			<Section title="What was actually spent, year by year">
				<TimeSeriesChart
					title="Spending and revenue in the yearly accounts"
					description={level === 'toronto'
						? 'Everything the City and its agencies spent, including transit, police and depreciation of buildings and equipment.'
						: 'All ministries together, from the audited Public Accounts.'}
					data={d.annual_accounts.timeline}
					events={ELECTIONS[level]}
				/>
				<DataTable
					caption="{title}, actual spending by year"
					columns={accountColumns}
					rows={d.annual_accounts.rows?.rows}
					totalRows={d.annual_accounts.rows?.total_rows}
					sources={d.annual_accounts.rows?.sources}
					searchLabel={level === 'toronto' ? 'Search service, sector or year' : 'Search ministry, sector or year'}
				/>
			</Section>
		{/if}
		<Section title="By sector" columns>
			<StackedAreaChart
				title="What the money is spent on"
				description="Each band is one sector’s part of total spending."
				data={d.sector_share}
			/>
			<TimeSeriesChart
				title="Spending in each sector"
				description="Per-person figures after inflation show whether a sector really grew."
				data={d.sector_spending}
				height={360}
			/>
		</Section>
		<Section title="By organization">
			<Treemap
				title="{bodies} by size"
				description="The larger the box, the more money. Colours show the sector that gets most of it, and smaller boxes inside are programs."
				data={d.organizations}
			/>
			<BudgetVsActualBars
				title="Budget and actual spending"
				description="Bars show what was spent, and the dark tick shows the budget. The percentage is how far spending landed from budget."
				data={d.budget_vs_actual}
			/>
			{#if d.spending_by_type}
				<RankedBarChart
					title="What departments spend on"
					description="Transfers to people, provinces and organizations are the largest part."
					data={d.spending_by_type}
				/>
			{/if}
			{#if d.revenue_sources}
				<RankedBarChart
					title="Where the operating budget’s money comes from"
					description="Subsidies are money passed down by Ontario and the federal government."
					data={d.revenue_sources}
				/>
			{/if}
		</Section>
		<Section title="All programs">
			<DataTable
				caption="{title} programs, budget and actual"
				{columns}
				rows={d.programs?.rows}
				totalRows={d.programs?.total_rows}
				sources={d.programs?.sources}
				searchLabel="Search programs"
			/>
		</Section>
		{#if d.payees}
			<Section title="Who was paid">
				{#if d.top_suppliers}
					<RankedBarChart
						title="Largest suppliers"
						description="Paid by ministries for goods and services."
						data={d.top_suppliers}
					/>
				{/if}
				<DataTable
					caption="{title}, payments by payee"
					columns={payeeColumns}
					rows={d.payees.rows}
					totalRows={d.payees.total_rows}
					sources={d.payees.sources}
					searchLabel="Search payee or organization"
				/>
			</Section>
		{/if}
		{#if level === 'ontario'}<PublicSalaries data={d.public_salaries} />{/if}
	{/snippet}
</PageShell>
