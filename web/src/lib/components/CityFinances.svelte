<!-- Toronto beyond its spending: property tax, debt, reserves, the companies it owns, and its staff. -->
<script lang="ts">
	import LinePanels from '#lib/charts/LinePanels.svelte';
	import RankedBarChart from '#lib/charts/RankedBarChart.svelte';
	import StackedAreaChart from '#lib/charts/StackedAreaChart.svelte';
	import TimeSeriesChart from '#lib/charts/TimeSeriesChart.svelte';
	import type { CityFinancesData } from '#lib/data/types.ts';
	import Fold from './Fold.svelte';
	import Section from './Section.svelte';
	let { data }: { data: CityFinancesData } = $props();
</script>

<Section title="Property tax" intro="The City bills it all. Part goes to the school system, at a rate the Province sets.">
	<TimeSeriesChart title="Property tax billed" description="What was billed in the year, before amounts later written off." data={data.tax_levy} level="toronto" />
	<RankedBarChart title="Who pays the property tax" description="The City’s part, by class of property." data={data.tax_by_class} />
</Section>
<Section title="Debt and reserves" intro="What the City owes and what it has set aside on December 31. Much of what is set aside may only be used for one purpose, so the two do not cancel out.">
	<TimeSeriesChart title="What the City owes" description="Long-term debt less the money already put aside to repay it." data={data.debt} level="toronto" />
	<RankedBarChart title="What the City borrowed for" description="The same debt by the service it was borrowed for." data={data.debt_by_purpose} />
	<StackedAreaChart title="What the City has set aside" description="Each column is the balance at the end of one year." data={data.reserves} opens="amount" />
	<Fold title="The companies the City owns" hint="Its share of what they earned, and what they paid it">
		<LinePanels title="The companies the City owns" description="Its share of their net income, and what they paid it. No company is listed for the years left blank." data={data.companies} />
	</Fold>
</Section>
<Section title="City staff">
	<LinePanels title="Positions by service" description="The largest services. Funded positions, whether or not they were filled." data={data.staff} />
	<Fold title="Police staff" hint="Officers and civilians, by the police service’s own count">
		<TimeSeriesChart title="Police staff" description="People on the police service’s staff each year, by its own count: another count than the funded positions above." data={data.police} />
	</Fold>
</Section>
