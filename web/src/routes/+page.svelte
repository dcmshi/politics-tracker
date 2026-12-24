<script lang="ts">
	import BalanceChart from '#lib/charts/BalanceChart.svelte';
	import HundredPanels from '#lib/charts/HundredPanels.svelte';
	import SankeyChart from '#lib/charts/SankeyChart.svelte';
	import TimeSeriesChart from '#lib/charts/TimeSeriesChart.svelte';
	import PageShell from '#lib/components/PageShell.svelte';
	import Section from '#lib/components/Section.svelte';
	import { ELECTIONS } from '#lib/data/events.ts';
	let { data } = $props();
</script>

<PageShell
	title="Where public money goes"
	intro="Spending by the Government of Canada, Ontario and the City of Toronto, built from the records they publish. Each figure links to its source."
	result={data.result}
>
	{#snippet lead(d)}
		<HundredPanels
			title="Where each $100 goes"
			description="Each government’s own spending by sector, per $100 spent. Do not add the panels together: money Ottawa transfers to Ontario is counted by both."
			data={d.per_hundred}
		/>
	{/snippet}
	{#snippet children(d)}
		<Section title="Surplus or deficit">
			<BalanceChart
				title="Federal revenue minus spending"
				description="Below zero is a deficit. Dollars of each year, not adjusted for inflation."
				data={d.federal_balance}
			/>
			<TimeSeriesChart
				title="Federal spending and revenue, month by month"
				description="Where the spending line sits above revenue, the government ran a deficit that month. Dotted lines mark federal elections."
				data={d.federal_monthly}
				events={ELECTIONS.federal}
			/>
		</Section>
		<Section title="Three governments over time">
			<TimeSeriesChart
				title="Spending by each government"
				description="Per person, each line is divided by that government’s own population. Totals overlap, because transfers from one government are spent by another."
				data={d.spending_by_level}
			/>
		</Section>
		<Section title="Ontario’s money, in and out">
			<SankeyChart
				title="Where Ontario’s money comes from and goes"
				description="Federal transfers, Ontario’s own revenue and borrowing on the left; what the province spends on the right, including what it passes to cities, schools and hospitals."
				data={d.money_flow}
			/>
		</Section>
	{/snippet}
</PageShell>
