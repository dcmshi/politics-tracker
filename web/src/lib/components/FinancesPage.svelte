<!--
	What a government lives on, owes, owns and employs: the page under LevelPage, one component for every
	government. As there, a null block that not every government publishes is left out.
-->
<script lang="ts">
	import BalanceChangeChart from '#lib/charts/BalanceChangeChart.svelte';
	import BudgetVsActualBars from '#lib/charts/BudgetVsActualBars.svelte';
	import LinePanels from '#lib/charts/LinePanels.svelte';
	import RankedBarChart from '#lib/charts/RankedBarChart.svelte';
	import SankeyChart from '#lib/charts/SankeyChart.svelte';
	import TimeSeriesChart from '#lib/charts/TimeSeriesChart.svelte';
	import { LEVELS } from '#lib/data/levels.ts';
	import type { LoadResult } from '#lib/data/load.ts';
	import type { FinancesPageData, Level, MidYearRow } from '#lib/data/types.ts';
	import Browse from './Browse.svelte';
	import CityFinances from './CityFinances.svelte';
	import CrownCorporations from './CrownCorporations.svelte';
	import type { Column } from './DataTable.svelte';
	import DebtSection from './DebtSection.svelte';
	import Fold from './Fold.svelte';
	import MoneyNotCollected from './MoneyNotCollected.svelte';
	import PageShell from './PageShell.svelte';
	import PublicSalaries from './PublicSalaries.svelte';
	import Section from './Section.svelte';
	import TaxMeasures from './TaxMeasures.svelte';

	let { level, result }: { level: Level; result: LoadResult<FinancesPageData> } = $props();
	const { title, intro } = $derived(LEVELS[level].finances);

	const requests: Column<MidYearRow>[] = [
		{ key: 'fiscal_year', label: 'Year' },
		{ key: 'organization', label: 'Ministry', wide: true },
		{ key: 'kind', label: 'Kind', wide: true },
		{ key: 'program', label: 'For', wide: true },
		{ key: 'amount', label: 'Asked for', format: 'cad' }
	];
</script>

{#snippet yearly(d: FinancesPageData)}
	<TimeSeriesChart
		title="Spending and revenue in the yearly accounts"
		description="Everything the government reports for the year, from its filed accounts."
		data={d.annual_accounts}
		{level}
	/>
{/snippet}
{#snippet byKind(d: FinancesPageData)}
	<LinePanels title="What each kind of revenue brings in" description="Each kind as a share of all revenue of the year." data={d.revenue_by_kind} />
{/snippet}

<PageShell {title} {intro} {level} {result}>
	{#snippet lead(d)}
		{#if d.whole_accounts || !d.annual_accounts}
			<TimeSeriesChart
				title="Revenue and spending of the whole government"
				description="Everything in its audited accounts. Where spending is above revenue, the government ran a deficit."
				data={d.whole_accounts}
				{level}
			/>
		{:else}
			{@render yearly(d)}
		{/if}
	{/snippet}
	{#snippet children(d)}
		{#if d.money_flow || d.revenue_by_kind || d.city_revenue}
			<Section title="Money in and out" was={['Yearly accounts']}>
				<!-- One chart leads: the newest year where it can be drawn whole, or the kinds of revenue. -->
				{#if d.money_flow}
					<SankeyChart
						title="Where federal money comes from and goes"
						description="Revenue and borrowing on the left, spending on the right."
						data={d.money_flow}
					/>
				{:else if d.city_revenue}
					<RankedBarChart
						title="Where the City’s money came from"
						description="All revenue in the yearly accounts, for services and for building projects."
						data={d.city_revenue}
					/>
				{:else}
					{@render byKind(d)}
				{/if}
				{#if d.money_flow && d.revenue_by_kind}
					<Fold title="Revenue over the years" hint="Each kind as a share of the whole">{@render byKind(d)}</Fold>
				{/if}
				{#if d.balance_changes}
					<Fold title="From the monthly deficit to the final one" hint="What is added once a year is over, and how much that usually is">
						<BalanceChangeChart
							title="How the federal result changed once the year was closed"
							description="The result in the final accounts less the result in the monthly accounts to March. Above zero: the deficit came out smaller."
							data={d.balance_changes}
						/>
					</Fold>
				{/if}
				{#if d.businesses}
					<Fold title="More on money in and out" hint="What the Province’s businesses bring in{d.annual_accounts ? '; revenue and spending as the ministries’ accounts count them' : ''}">
						<LinePanels
							title="What Ontario’s own businesses bring in"
							description="Profit the Province expects to receive from the companies it owns, as last forecast for each year. Dollars of each year."
							data={d.businesses}
						/>
						{#if d.annual_accounts}{@render yearly(d)}{/if}
					</Fold>
				{/if}
				{#if d.revenue_sources || d.development_charges}
					<Fold title="More on money in" hint="What pays for the operating budget, and what developers pay">
						{#if d.revenue_sources}
							<RankedBarChart
								title="Where the operating budget’s money comes from"
								description="Subsidies are money passed down by other governments."
								data={d.revenue_sources}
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
					</Fold>
				{/if}
			</Section>
		{/if}
		{#if d.debt}<DebtSection data={d.debt} {level} />{/if}
		{#if d.uncollected}<MoneyNotCollected data={d.uncollected} />{/if}
		{#if d.tax_measures}<TaxMeasures data={d.tax_measures} />{/if}
		{#if d.crown_corporations}<CrownCorporations data={d.crown_corporations} />{/if}
		{#if d.plan_by_type || d.mid_year_requests}
			<Section title="What was planned and asked for">
				{#if d.plan_by_type}
					<BudgetVsActualBars title="The plan and what was spent, by type" data={d.plan_by_type} />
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
		{/if}
		{#if d.city_finances}<CityFinances data={d.city_finances} />{/if}
		{#if d.public_salaries}<PublicSalaries data={d.public_salaries} />{/if}
	{/snippet}
</PageShell>
