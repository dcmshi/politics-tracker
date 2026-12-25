<script lang="ts">
	import { resolve } from '$app/paths';
	import LinePanels from '#lib/charts/LinePanels.svelte';
	import RankedBarChart from '#lib/charts/RankedBarChart.svelte';
	import StackedAreaChart from '#lib/charts/StackedAreaChart.svelte';
	import StackedLineCharts from '#lib/charts/StackedLineCharts.svelte';
	import TimeSeriesChart from '#lib/charts/TimeSeriesChart.svelte';
	import Browse from '#lib/components/Browse.svelte';
	import type { Column } from '#lib/components/DataTable.svelte';
	import InitiativeDetail from '#lib/components/InitiativeDetail.svelte';
	import LevelFilter from '#lib/components/LevelFilter.svelte';
	import PageShell from '#lib/components/PageShell.svelte';
	import Section from '#lib/components/Section.svelte';
	import { levelsIn } from '#lib/data/levels.ts';
	import { loadFile } from '#lib/data/load.ts';
	import type { CityContractRow, FundRecipientRow, GasTaxRow, LateProjectRow, Level, ReportRow, TransitBudgetYear, TransitFundRow, TransitTestRow } from '#lib/data/types.ts';
	let { data } = $props();

	const page = $derived(data.result.data);
	/** The government whose spenders are shown. One at a time: one pays another, so their figures overlap. */
	let picked = $state<Level | 'all'>('all');
	const governments = $derived(levelsIn(page?.organizations));
	const chosen = $derived(governments.find((l) => l === picked) ?? governments[0]);

	const budgetYears: Column<TransitBudgetYear>[] = [
		{ key: 'year', label: 'Year' },
		{ key: 'budget', label: 'Budget approved', format: 'cad' },
		{ key: 'budget_change', label: 'Budget, change', format: 'percent' },
		{ key: 'prices_change', label: 'Prices, change', format: 'percent' },
		{ key: 'trips_change', label: 'Trips, change', format: 'percent' },
		{ key: 'cost_change', label: 'What running it cost, change', format: 'percent' }
	];
	const contracts: Column<CityContractRow>[] = [
		{ key: 'description', label: 'What for', wide: true },
		{ key: 'organization', label: 'Awarded by', wide: true },
		{ key: 'vendor', label: 'Supplier', wide: true },
		{ key: 'contract_date', label: 'Date', format: 'date' },
		{ key: 'value', label: 'Ceiling at award', format: 'cad' },
		{ key: 'procurement_method', label: 'How awarded', map: { competitive: 'Competition', advance_notice: 'Advance notice', non_competitive: 'No competition', unknown: 'Not stated' } }
	];
	const audits: Column<ReportRow>[] = [
		{ key: 'title', label: 'Report', wide: true },
		{ key: 'published', label: 'Published', format: 'date' },
		{ key: 'is_read', label: 'Read by this site', format: 'yes_no' },
		{ key: 'url', label: 'At the source', format: 'link' }
	];
	const late: Column<LateProjectRow>[] = [
		{ key: 'title', label: 'Project', wide: true },
		{ key: 'category', label: 'Kind' },
		{ key: 'recipient', label: 'Recipient', wide: true },
		{ key: 'province', label: 'Province' },
		{ key: 'planned_end', label: 'Newest planned end', format: 'date' },
		{ key: 'actual_end', label: 'Actual end', format: 'date' },
		{ key: 'months_late', label: 'Months late', format: 'count' },
		{ key: 'total_cost', label: 'Total cost', format: 'cad' }
	];
	const tests: Column<TransitTestRow>[] = [
		{ key: 'municipality', label: 'Service' },
		{ key: 'fare_share', label: 'Cost paid by fares', format: 'percent' },
		{ key: 'fare_share_before', label: 'Its average before the pandemic', format: 'percent' },
		{ key: 'fall', label: 'Fall', format: 'points' },
		{ key: 'below_past', label: 'Further below its past than usual', format: 'yes_no' },
		{ key: 'net_cost_per_trip', label: 'Cost of a trip beyond fares', format: 'cad_each' },
		{ key: 'above_peers', label: 'In the highest quarter', format: 'yes_no' },
		{ key: 'trips', label: 'Trips', format: 'count' }
	];
	const recipients: Column<FundRecipientRow>[] = [
		{ key: 'recipient', label: 'Recipient', wide: true },
		{ key: 'kind', label: 'Kind' },
		{ key: 'province', label: 'Province' },
		{ key: 'fiscal_year', label: 'Year' },
		{ key: 'amount', label: 'Set aside', format: 'cad' },
		{ key: 'prior_amount', label: 'Year before', format: 'cad' },
		{ key: 'all_years', label: 'All years', format: 'cad' },
		{ key: 'since', label: 'Since' }
	];
	const transitFund: Column<TransitFundRow>[] = [
		{ key: 'recipient', label: 'Transit service', wide: true },
		{ key: 'province', label: 'Province' },
		{ key: 'amount', label: 'Ten years', format: 'cad' }
	];
	const gasTax: Column<GasTaxRow>[] = [
		{ key: 'municipality', label: 'Municipality' },
		{ key: 'year', label: 'Year' },
		{ key: 'amount', label: 'Gas tax money', format: 'cad' },
		{ key: 'share', label: 'Share of all', format: 'percent' },
		{ key: 'prior_amount', label: 'Year before', format: 'cad' }
	];
</script>

{#snippet government()}<LevelFilter bind:value={() => chosen ?? 'all', (v) => (picked = v)} levels={governments} all={false} />{/snippet}

<PageShell
	title="Transportation"
	intro="What the TTC costs to run and who pays for it, then GO, other transit, roads and the projects that build them."
	result={data.result}
>
	{#snippet lead(d)}
		<StackedAreaChart
			title="What a TTC trip costs and who pays"
			description="The cost of running the TTC, divided by its trips. “Not covered by fares” is what governments paid and what the TTC earned from advertising and rent."
			data={d.ttc_who_pays}
		/>
	{/snippet}
	{#snippet children(d)}
		<Section title="Did the TTC’s cost rise, or did riders fall?">
			<StackedLineCharts
				title="The TTC’s cost and trips against the last year before the pandemic"
				description="That year is 100% in both charts, which share one scale."
				panels={[
					{ label: 'Cost of running it', data: d.ttc_cost_index },
					{ label: 'Trips', data: d.ttc_trips_index }
				]}
			/>
			<TimeSeriesChart
				title="TTC trips since 1985"
				description="Trips in each year. A ride with a transfer is one trip."
				data={d.ttc_long_run}
				level="toronto"
			/>
			<TimeSeriesChart
				title="Cost of each TTC trip beyond what riders pay"
				description="As published, and in the dollars of one year so that prices do not count."
				data={d.ttc_net_cost}
				level="toronto"
			/>
		</Section>
		<Section title="The TTC against its own past, and against others" columns>
			<div class="stack">
				<TimeSeriesChart
					title="The part of the TTC’s running cost that fares pay"
					description="Each year, beside its own average before the pandemic and the middle of Ontario’s larger services."
					data={d.ttc_against_past}
					level="toronto"
				/>
				<!-- Under the shorter of the two charts, so that both findings start side by side. -->
				<Browse title="Both tests for each larger Ontario service" data={d.transit_tests} columns={tests} searchLabel="Search municipality" />
			</div>
			<RankedBarChart
				title="The TTC beside other Ontario transit"
				description="Cost of each trip beyond what riders paid, lowest first, in the larger services."
				data={d.transit_compared}
			/>
		</Section>
		{#if d.signals && d.initiatives}
			<Section
				title="The TTC under “worth a closer look”"
				intro="Fixed rules that the TTC’s figures match, with the ordinary reason for each. A prompt to ask questions, not proof of waste."
			>
				<div class="card">
					{#each d.initiatives as initiative (initiative.id)}
						<InitiativeDetail {initiative} signals={d.signals} marked={d.marked_years} />
					{/each}
					<p><a href={resolve('/flags')}>Every program and organization worth a closer look</a></p>
				</div>
			</Section>
		{/if}
		<Section title="Who pays for the TTC">
			<StackedLineCharts
				title="Each government’s part of the TTC"
				description="Dollars for each Toronto resident in the year, on one scale. Running costs are those fares did not cover. “City, other” takes in what the TTC earned from advertising and rent."
				panels={[
					{ label: 'Running costs', data: d.ttc_running_funding },
					{ label: 'Building', data: d.ttc_building_funding }
				]}
			/>
		</Section>
		<Section title="The TTC in the City’s budgets">
			<TimeSeriesChart
				title="The TTC’s approved operating budget"
				description="What council approved for the year, before fares and grants."
				data={d.ttc_budget}
				level="toronto"
			/>
			<Browse title="The TTC’s budget each year, beside prices and trips" data={d.ttc_budget_changes} columns={budgetYears} searchLabel="Search year" />
			<StackedAreaChart
				title="What the TTC’s building budget is for"
				description="The capital budget approved for each year, by the City’s reason for the work."
				data={d.ttc_capital}
			/>
			<RankedBarChart
				title="The TTC’s ten-year building plan"
				description="The largest items of the newest plan, as the City names them."
				data={d.ttc_projects}
			/>
		</Section>
		<Section title="Pay, contracts and audits at the TTC">
			<TimeSeriesChart
				title="TTC staff on Ontario’s salary list"
				description="Everyone paid $100,000 or more, and only those paid above the original line after inflation. No names."
				data={d.ttc_pay}
			/>
			<Browse title="City contracts that name the TTC" data={d.ttc_contracts} columns={contracts} searchLabel="Search work or supplier" />
			{#if d.ttc_audits}
				<Browse title="Auditor general’s reports about the TTC" data={d.ttc_audits} columns={audits} searchLabel="Search reports" />
			{/if}
		</Section>
		<Section title="GO and transit across Canada">
			<LinePanels
				own
				title="Transit trips by month"
				description="Each has a scale of its own: compare the shapes, not the heights. All transit in Canada takes in the other two."
				data={d.trips_monthly}
			/>
			<TimeSeriesChart
				title="Ontario’s subsidy for each GO trip"
				description="GO Transit and the airport train, complete fiscal years. The subsidy also pays for work that carries no riders, so this is the most it can be."
				data={d.go_subsidy}
			/>
		</Section>
		<Section title="Transit and road projects">
			<RankedBarChart
				title="The costliest transit projects on Ontario’s list"
				description="Published cost of each, as it stands now."
				data={d.transit_projects}
			/>
			<RankedBarChart
				title="Federal transport projects that finished late"
				description="Share that ended a year or more after the newest planned date, by kind."
				data={d.late_projects}
			/>
			<Browse title="Federal transport projects that finished a year or more late" data={d.late_project_list} columns={late} searchLabel="Search project or recipient" />
			<RankedBarChart
				title="Ontario’s highway contracts by expected cost"
				description="Number of contracts planned or under way. Only a range of cost is published for each, so there is no total."
				data={d.highways}
			/>
			<p>For every project, with a map, see <a href={resolve('/infrastructure')}>Infrastructure</a>.</p>
		</Section>
		<Section
			title="What Ottawa sets aside for cities"
			intro="Two federal funds, as announced: not what was spent. The cities count this money as income when they use it, and Ottawa counts it as a transfer, so never add it to either."
		>
			<TimeSeriesChart
				title="Toronto’s part of the federal fund for cities"
				description="The Community-Building Fund, once the Gas Tax Fund. What Ottawa sets aside for each fiscal year, and what the City counts as income from it in each calendar year: one sum from both ends."
				data={d.city_fund}
			/>
			<RankedBarChart
				title="The federal fund for cities, by municipality"
				description="The largest amounts the Community-Building Fund sets aside in Ontario. Cities choose what to spend it on: transit, roads, water and more."
				data={d.fund_cities}
			/>
			<Browse
				title="The federal fund for cities: every recipient in Canada"
				remote={d.record_lists.community_building_fund
					? { count: d.record_lists.community_building_fund, load: () => loadFile({ sample: data.result.status === 'sample' }, 'transportation/community_building_fund') }
					: undefined}
				columns={recipients}
				searchLabel="Search municipality or province"
			/>
			<RankedBarChart title="The federal transit fund over ten years" description="The steady part of the Canada Public Transit Fund, by transit service: ten years in one sum." data={d.transit_fund} />
			<Browse title="The federal transit fund: every transit service" data={d.transit_fund_list} columns={transitFund} searchLabel="Search service or province" />
		</Section>
		<Section title="Who spends the transport money">
			<RankedBarChart
				title="Transport spending by organization"
				description="One government at a time: money one passes to another is counted by both."
				data={d.organizations?.find((block) => block.level === chosen)}
				controls={government}
			/>
			<Browse title="Provincial gas tax money for transit, by municipality" data={d.gas_tax} columns={gasTax} searchLabel="Search municipality" />
		</Section>
	{/snippet}
</PageShell>

<style>
	.card {
		background: var(--surface);
		border: 1px solid var(--rule);
		border-radius: var(--radius);
		padding: var(--s5);
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		gap: var(--s4);
		font-size: var(--text-sm);
	}
	@media (max-width: 40rem) {
		.card {
			padding: var(--s4);
		}
	}
</style>
