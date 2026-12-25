<!--
	The page of every government. Which sections appear depends only on which blocks its data
	file holds: a null block that not every government publishes is left out.
-->
<script lang="ts">
	import { resolve } from '$app/paths';
	import BudgetVsActualBars from '#lib/charts/BudgetVsActualBars.svelte';
	import LinePanels from '#lib/charts/LinePanels.svelte';
	import RankedBarChart from '#lib/charts/RankedBarChart.svelte';
	import SankeyChart from '#lib/charts/SankeyChart.svelte';
	import ShareBarsChart from '#lib/charts/ShareBarsChart.svelte';
	import StackedAreaChart from '#lib/charts/StackedAreaChart.svelte';
	import TargetDots from '#lib/charts/TargetDots.svelte';
	import TimeSeriesChart from '#lib/charts/TimeSeriesChart.svelte';
	import Treemap from '#lib/charts/Treemap.svelte';
	import { LEVELS } from '#lib/data/levels.ts';
	import { withQuery } from '#lib/data/query.svelte.ts';
	import type { LoadResult } from '#lib/data/load.ts';
	import { SECTOR_LABEL } from '#lib/data/sectors.ts';
	import type { AccountRow, Level, LevelPageData, MidYearRow, PayeeRow, ProgramRow, TargetYearRow } from '#lib/data/types.ts';
	import Browse from './Browse.svelte';
	import CityFinances from './CityFinances.svelte';
	import CrownCorporations from './CrownCorporations.svelte';
	import type { Column } from './DataTable.svelte';
	import DebtSection from './DebtSection.svelte';
	import Fold from './Fold.svelte';
	import MoneyNotCollected from './MoneyNotCollected.svelte';
	import PageShell from './PageShell.svelte';
	import PublicSalaries from './PublicSalaries.svelte';
	import SchoolBoards from './SchoolBoards.svelte';
	import Section from './Section.svelte';
	import TaxMeasures from './TaxMeasures.svelte';

	let { level, result }: { level: Level; result: LoadResult<LevelPageData> } = $props();
	const { title, intro, bodies, body } = $derived(LEVELS[level]);

	const programs: Column<ProgramRow>[] = $derived([
		{ key: 'organization', label: 'Organization', wide: true },
		{ key: 'program', label: 'Program', wide: true },
		{ key: 'sector', label: 'Sector', map: SECTOR_LABEL },
		{ key: 'fiscal_year', label: 'Year' },
		{ key: 'budget', label: result.data?.programs_budget_label ?? 'Budget', format: 'cad_compact' },
		{ key: 'actual', label: 'Spent', format: 'cad_compact' },
		{ key: 'variance', label: 'Difference', format: 'percent' },
		{ key: 'note', label: 'Note', wide: true, optional: true }
	]);
	const grouped = $derived(result.data?.annual_accounts?.rows?.rows.some((r) => r.program));
	const accounts: Column<AccountRow>[] = $derived([
		{ key: 'fiscal_year', label: 'Year' },
		{ key: 'organization', label: body, wide: true },
		...(grouped ? [{ key: 'program', label: 'Group' } as const] : []),
		{ key: 'sector', label: 'Sector', map: SECTOR_LABEL },
		{ key: 'actual', label: 'Spent', format: 'cad' }
	]);
	const payees: Column<PayeeRow>[] = [
		{ key: 'payee', label: 'Paid to', wide: true },
		{ key: 'organization', label: 'Paid by', wide: true },
		{ key: 'payment_type', label: 'Kind', map: { vendor: 'Supplier', transfer: 'Transfer', other: 'Other' } },
		{ key: 'amount', label: 'Amount', format: 'cad' }
	];
	const requests: Column<MidYearRow>[] = [
		{ key: 'fiscal_year', label: 'Year' },
		{ key: 'organization', label: 'Ministry', wide: true },
		{ key: 'kind', label: 'Kind', wide: true },
		{ key: 'program', label: 'For', wide: true },
		{ key: 'amount', label: 'Asked for', format: 'cad' }
	];
	const targets: Column<TargetYearRow>[] = [
		{ key: 'fiscal_year', label: 'Year' },
		{ key: 'met', label: 'Met', format: 'count' },
		{ key: 'not_met', label: 'Not met', format: 'count' },
		{ key: 'to_be_achieved', label: 'To be achieved later', format: 'count' },
		{ key: 'not_available', label: 'No result published', format: 'count' }
	];
</script>

<PageShell {title} {intro} {level} {result}>
	{#snippet lead(d)}
		<TimeSeriesChart
			title="Actual spending per year"
			description="Complete fiscal years."
			data={d.annual_spending}
			{level}
		/>
	{/snippet}
	{#snippet children(d)}
		<Section title="By sector">
			<StackedAreaChart
				title="What the money is spent on"
				description="Each band is one sector’s part of total spending."
				data={d.sector_share}
			/>
			<LinePanels
				title="Spending in each sector"
				description="The largest sectors, one at a time against the others."
				data={d.sector_spending}
			/>
			{#if d.provincial_health}
				<TimeSeriesChart
					title="Health spending over the long run"
					description="What the province pays for health, whichever ministry pays it. The newest years are forecasts."
					data={d.provincial_health}
					{level}
				/>
			{/if}
		</Section>
		<Section title="By organization">
			<Treemap
				title="{bodies} by size"
				description="The larger the box, the more money. Boxes inside are programs, coloured by the sector each one serves."
				data={d.organizations}
			/>
			<BudgetVsActualBars title="Budget and actual spending" data={d.budget_vs_actual} />
			{#if d.spending_by_type}
				<RankedBarChart
					title="What departments spend on"
					description="Transfers go to people, provinces and organizations."
					data={d.spending_by_type}
				/>
			{/if}
			{#if d.plan_by_type}
				<Fold title="By type, against the plan" hint="What departments planned to spend on staff, transfers and the rest, and what they spent">
					<BudgetVsActualBars title="The plan and what was spent, by type" data={d.plan_by_type} />
				</Fold>
			{/if}
			{#if d.revenue_sources}
				<RankedBarChart
					title="Where the operating budget’s money comes from"
					description="Subsidies are money passed down by other governments."
					data={d.revenue_sources}
				/>
			{/if}
			<p>To follow one {body.toLowerCase()} down to its programs and records, for any year, <a href={withQuery(resolve('/explore'), { gov: level })}>explore the spending</a>.</p>
			<Browse title="All programs" data={d.programs} columns={programs} searchLabel="Search programs" />
		</Section>
		{#if d.results_by_year || d.results_by_department}
			<Section title="Results">
				<ShareBarsChart
					title="Targets departments set themselves"
					description="Every published target, by outcome in each year’s results reports."
					data={d.results_by_year}
					parts={[
						{ key: 'met', label: 'Met', tone: 'mark' },
						{ key: 'not_met', label: 'Not met', tone: 'dark' },
						{ key: 'to_be_achieved', label: 'To be achieved later', tone: 'grey' },
						{ key: 'not_available', label: 'No result published', tone: 'light' }
					]}
					name={(r) => ({ label: r.fiscal_year })}
					columns={targets}
				/>
				<TargetDots title="Targets met by department" data={d.results_by_department} />
			</Section>
		{/if}
		<Section title="Through the year">
			<TimeSeriesChart
				title="Spending at the finest detail published"
				description="Unaudited where it is monthly or quarterly. A dashed line marks a change in what is counted."
				data={d.spending_timeline}
				{level}
			/>
			{#if d.outlook}
				<RankedBarChart
					title="The year under way, by ministry"
					description="The largest ministries: what each is expected to have spent by the end of the year, and how far that has moved from its budget."
					data={d.outlook}
				/>
			{/if}
			{#if d.mid_year_requests}
				<RankedBarChart
					title="Money asked for during the year"
					description="Supplementary Estimates: what ministries asked the legislature to add after the year had begun."
					data={d.mid_year_requests.by_year}
				/>
				<Browse title="What the extra money was for" data={d.mid_year_requests.rows} columns={requests} searchLabel="Search ministry, program or year" />
			{/if}
		</Section>
		{#if d.whole_accounts || d.revenue_by_kind}
			{#snippet byYear()}
				<TimeSeriesChart
					title="Revenue and spending of the whole government"
					description="Everything in its audited accounts. Where spending is above revenue, the government ran a deficit."
					data={d.whole_accounts}
					{level}
				/>
			{/snippet}
			<Section title="Money in and out">
				<!-- One chart leads: the newest year where it can be drawn whole, or every year. -->
				{#if d.money_flow}
					<SankeyChart
						title="Where federal money comes from and goes"
						description="Revenue and borrowing on the left, spending on the right."
						data={d.money_flow}
					/>
				{:else}
					{@render byYear()}
				{/if}
				<Fold
					title="More on money in and out"
					hint="{d.money_flow ? 'Revenue and spending of every year, and each' : 'Each'} kind of revenue as a share of the whole{d.businesses ? '; what the Province’s businesses bring in' : ''}"
				>
					{#if d.money_flow}{@render byYear()}{/if}
					<LinePanels title="What each kind of revenue brings in" description="Each kind as a share of all revenue of the year." data={d.revenue_by_kind} />
					{#if d.businesses}
						<LinePanels
							title="What Ontario’s own businesses bring in"
							description="Profit the Province expects to receive from the companies it owns, as last forecast for each year. Dollars of each year."
							data={d.businesses}
						/>
					{/if}
				</Fold>
			</Section>
		{/if}
		{#if d.debt}<DebtSection data={d.debt} {level} />{/if}
		{#if d.uncollected}<MoneyNotCollected data={d.uncollected} />{/if}
		{#if d.tax_measures}<TaxMeasures data={d.tax_measures} />{/if}
		{#if d.crown_corporations}<CrownCorporations data={d.crown_corporations} />{/if}
		{#if d.annual_accounts}
			<Section title="Yearly accounts">
				<TimeSeriesChart
					title="Spending and revenue in the yearly accounts"
					description="Everything the government reports for the year, from its filed accounts."
					data={d.annual_accounts.timeline}
					{level}
				/>
				{#if d.city_revenue}
					<RankedBarChart
						title="Where the City’s money came from"
						description="All revenue in the yearly accounts, for services and for building projects."
						data={d.city_revenue}
					/>
				{/if}
				{#if d.development_charges}
					<TimeSeriesChart
						title="What developers paid the City"
						description="Development charges collected each year less refunds, not adjusted for inflation."
						data={d.development_charges}
						{level}
					/>
				{/if}
				<Browse
					title="Actual spending by year"
					data={d.annual_accounts.rows}
					columns={accounts}
					searchLabel="Search {body.toLowerCase()}, sector or year"
				/>
			</Section>
		{/if}
		{#if d.city_finances}<CityFinances data={d.city_finances} />{/if}
		{#if d.school_boards}<SchoolBoards data={d.school_boards} />{/if}
		{#if d.social_assistance}
			<Section title="Social assistance">
				<TimeSeriesChart
					title="Cases on social assistance"
					description="Families and single people on Ontario Works, the disability program and what came before them, in an average month. A count of cases, not of dollars."
					data={d.social_assistance}
					{level}
				/>
			</Section>
		{/if}
		{#if d.payees}
			<Section title="Who was paid">
				{#if d.top_suppliers}
					<RankedBarChart title="Largest suppliers" description="Paid for goods and services." data={d.top_suppliers} />
				{/if}
				<Browse title="Payments by payee" data={d.payees} columns={payees} searchLabel="Search payee or organization" />
			</Section>
		{/if}
		{#if d.public_salaries}<PublicSalaries data={d.public_salaries} />{/if}
	{/snippet}
</PageShell>
