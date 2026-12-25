<!-- What a government owes and the interest it pays. What is owed on a day and what is paid in a year are never in one plot, and nor are the rates of the day. -->
<script lang="ts">
	import StackedAreaChart from '#lib/charts/StackedAreaChart.svelte';
	import TimeSeriesChart from '#lib/charts/TimeSeriesChart.svelte';
	import type { DebtData, Level } from '#lib/data/types.ts';
	import Fold from './Fold.svelte';
	import Section from './Section.svelte';
	let { data, level }: { data: DebtData; level: Level } = $props();
</script>

<Section title="Debt and interest" intro="What is owed on the last day of each fiscal year, and what it costs to carry. A dashed line marks a change in the accounts: do not compare across it.">
	<TimeSeriesChart
		title="What the government owes"
		description="Net debt is everything owed less cash and other financial assets.{data.owed_to_gdp ? ' The accumulated deficit also takes off what the government has built and bought.' : ''}"
		data={data.owed}
		{level}
	/>
	<TimeSeriesChart
		title="Interest as a share of revenue"
		description="How much of what comes in goes to interest before anything else is paid for."
		data={data.interest_to_revenue}
		{level}
		height={260}
	/>
	<Fold
		title="More on debt and interest"
		hint="What is owed beside {data.owed_to_gdp ? 'the size of the economy' : 'a year’s revenue'}, interest in dollars{data.interest_by_kind ? ', what the interest is paid on' : ''}{data.rates ? ', interest rates of the day' : ''}"
	>
		{#if data.owed_to_gdp}
			<TimeSeriesChart
				title="What is owed beside the size of the economy"
				description="The accumulated deficit as a share of everything Canada produces in a year (GDP)."
				data={data.owed_to_gdp}
				{level}
				height={260}
			/>
		{/if}
		{#if data.owed_to_revenue}
			<TimeSeriesChart
				title="What is owed beside a year’s revenue"
				description="Net debt as a share of all revenue of the year. At 200%, two years of revenue are owed. The share of the province’s economy is not published in these tables."
				data={data.owed_to_revenue}
				{level}
				height={260}
			/>
		{/if}
		<TimeSeriesChart title="Interest on the debt" description="All interest of the year." data={data.interest} {level} />
		{#if data.interest_by_kind}
			<StackedAreaChart title="What the interest is paid on" description="Each column is one year, split by kind of debt." data={data.interest_by_kind} opens="amount" />
		{/if}
		{#if data.rates}
			<TimeSeriesChart
				title="Interest rates of the day"
				description="What new borrowing costs, averaged over each fiscal year. Most debt was borrowed in earlier years, at the rates of those years."
				data={data.rates}
				height={220}
			/>
		{/if}
	</Fold>
</Section>
