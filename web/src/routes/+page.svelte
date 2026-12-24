<script lang="ts">
	import SankeyChart from '#lib/charts/SankeyChart.svelte';
	import TimeSeriesChart from '#lib/charts/TimeSeriesChart.svelte';
	import Notes from '#lib/components/Notes.svelte';
	import PageShell from '#lib/components/PageShell.svelte';
	import StatRow from '#lib/components/StatRow.svelte';
	import { ELECTIONS } from '#lib/data/events.ts';
	let { data } = $props();
</script>

<PageShell
	title="Where public money goes"
	intro="Spending by the Government of Canada, Ontario and the City of Toronto, built from the records they publish. Each figure links to its source."
	result={data.result}
>
	{#snippet children(d)}
		<StatRow stats={d.stats} />
		<Notes notes={d.notes} />
		<TimeSeriesChart
			title="Federal spending and revenue, month by month"
			description="Where the spending line sits above revenue, the government ran a deficit that month. Dotted lines mark federal elections."
			data={d.federal_monthly}
			events={ELECTIONS.federal}
		/>
		<SankeyChart
			title="Where Ontario’s money comes from and goes"
			description="Federal transfers, Ontario’s own revenue and borrowing on the left; what the province spends on the right, including what it passes to cities, schools and hospitals."
			data={d.money_flow}
		/>
		<TimeSeriesChart
			title="Spending by each government"
			description="Per person, each line is divided by that government’s own population. Totals overlap, because transfers from one government are spent by another."
			data={d.spending_by_level}
		/>
	{/snippet}
</PageShell>
