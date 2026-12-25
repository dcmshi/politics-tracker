<script lang="ts">
	import BalanceChart from '#lib/charts/BalanceChart.svelte';
	import RankedBarChart from '#lib/charts/RankedBarChart.svelte';
	import HundredPanels from '#lib/charts/HundredPanels.svelte';
	import SankeyChart from '#lib/charts/SankeyChart.svelte';
	import TimeSeriesChart from '#lib/charts/TimeSeriesChart.svelte';
	import PageShell from '#lib/components/PageShell.svelte';
	import Section from '#lib/components/Section.svelte';
	import WaysIn from '#lib/components/WaysIn.svelte';
	let { data } = $props();
</script>

<PageShell
	title="Where public money goes in Canada"
	flag
	intro="What the federal government, Ontario and the City of Toronto spend, from the records they publish."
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
		<Section title="Where to look next"><WaysIn /></Section>
		<Section title="Surplus or deficit">
			<BalanceChart
				title="Federal revenue minus spending"
				description="By the unaudited monthly accounts, before year-end changes. Below zero is a deficit. Dollars of each year, not adjusted for inflation."
				data={d.federal_balance}
			/>
			<TimeSeriesChart
				title="Federal spending and revenue, month by month"
				description="Where the spending line sits above revenue, the government ran a deficit that month."
				data={d.federal_monthly}
				level="federal"
			/>
		</Section>
		<Section title="Three governments over time">
			<TimeSeriesChart
				title="Spending by each government"
				description="Per person, each line is divided by that government’s own population. Totals overlap, because transfers from one government are spent by another."
				data={d.spending_by_level}
			/>
		</Section>
		<Section title="All governments together">
			<RankedBarChart
				title="What every government in Canada spends together"
				description="Federal, provincial, territorial and local governments as if they were one, so money passed between them is counted once. Do not compare it with the other charts on this page."
				data={d.all_governments}
			/>
			<TimeSeriesChart
				title="Revenue and costs of every government together"
				description="The same governments as one, from another table of Statistics Canada. Where costs are above revenue, governments together ran a deficit."
				data={d.all_governments_accounts}
			/>
			<TimeSeriesChart
				title="What every government owes together"
				description="All debts less financial assets, at the end of each fiscal year."
				data={d.all_governments_debt}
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
