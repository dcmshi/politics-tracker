<script lang="ts">
	import YearEndChart from '#lib/charts/YearEndChart.svelte';
	import Browse from '#lib/components/Browse.svelte';
	import CloserLook from '#lib/components/CloserLook.svelte';
	import type { Column } from '#lib/components/DataTable.svelte';
	import PageShell from '#lib/components/PageShell.svelte';
	import Section from '#lib/components/Section.svelte';
	import type { MonthProfileRow } from '#lib/data/types.ts';
	let { data } = $props();

	const months: Column<MonthProfileRow>[] = [
		{ key: 'month_name', label: 'Month', sortKey: 'month' },
		{ key: 'federal_contract_count', label: 'Federal contracts, by number', format: 'percent' },
		{ key: 'federal_contract_value', label: 'By value', format: 'percent' },
		{ key: 'toronto_contract_count', label: 'Toronto contracts, by number', format: 'percent' },
		{ key: 'toronto_contract_value', label: 'Toronto, by value', format: 'percent' },
		{ key: 'toronto_card_value', label: 'Toronto purchasing cards', format: 'percent' }
	];
</script>

<PageShell
	title="Worth a closer look"
	intro="Programs, organizations and contracts that match a fixed rule. A signal is a prompt to ask questions, not proof of waste: many have an ordinary explanation."
	result={data.result}
>
	{#snippet lead(d)}<CloserLook data={d} />{/snippet}
	{#snippet children(d)}
		<Section title="Is there a year-end rush?">
			<YearEndChart
				title="Records by month of the fiscal year"
				description="Counting contracts, because a single very large one can fill a month by value. The fiscal year ends in March federally and in December in Toronto."
				data={d.year_end}
			/>
			<Browse title="Share of the year by month, by number and value" data={d.month_profile} columns={months} searchLabel="Search month" />
		</Section>
	{/snippet}
</PageShell>
