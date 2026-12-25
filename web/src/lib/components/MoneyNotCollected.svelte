<!-- Taxes owed, debts given up, and money and property lost: three counts of three things, each on its own scale. Organizations only, never a person. -->
<script lang="ts">
	import RankedBarChart from '#lib/charts/RankedBarChart.svelte';
	import StackedAreaChart from '#lib/charts/StackedAreaChart.svelte';
	import { loadFile } from '#lib/data/load.ts';
	import { usePage } from '#lib/data/page-context.ts';
	import type { LossRow, UncollectedData, WrittenOffRow } from '#lib/data/types.ts';
	import Browse from './Browse.svelte';
	import type { Column } from './DataTable.svelte';
	import Fold from './Fold.svelte';
	import Section from './Section.svelte';
	import StatRow from './StatRow.svelte';
	let { data }: { data: UncollectedData } = $props();
	const page = usePage();
	const from = () => ({ sample: page.sample() });

	const writtenOff: Column<WrittenOffRow>[] = [
		{ key: 'fiscal_year', label: 'Year' },
		{ key: 'organization', label: 'Organization', wide: true },
		{ key: 'action', label: 'What was done' },
		{ key: 'law', label: 'Under which law', wide: true },
		{ key: 'amount', label: 'Amount', format: 'cad' }
	];
	const losses: Column<LossRow>[] = [
		{ key: 'fiscal_year', label: 'Year' },
		{ key: 'organization', label: 'Organization', wide: true },
		{ key: 'kind', label: 'What was lost', wide: true },
		{ key: 'amount', label: 'Lost', format: 'cad' },
		{ key: 'recovered', label: 'Recovered that year', format: 'cad' },
		{ key: 'expected', label: 'Expected back', format: 'cad' },
		{ key: 'not_expected', label: 'Not expected back', format: 'cad' }
	];
</script>

<Section title="Money not collected" intro="Taxes that are owed, debts the government gave up on, and money and property it lost. These are different things: never add them together.">
	<StatRow stats={data.stats} />
	<StackedAreaChart
		title="Taxes owed and not yet paid"
		description="Income tax, GST and other taxes assessed and unpaid on March 31, by how long they had been owed."
		data={data.taxes_owed}
		opens="amount"
	/>
	<Fold title="Debts given up and losses" hint="By year and by organization">
		<StackedAreaChart
			title="Debts written off, forgiven or waived"
			description="Written off: collection has failed. Forgiven: the law lets the debtor off, as with some student loans. Remitted or waived: the government decided not to charge it."
			data={data.written_off}
			opens="amount"
		/>
		<StackedAreaChart
			title="Public money and property lost"
			description="Each loss in the year it was first reported. Part of it is recovered later."
			data={data.losses}
			opens="amount"
		/>
		<RankedBarChart title="Who gave up the most" description="Organizations that collect taxes, loans or benefits paid by mistake have the most to write off." data={data.written_off_by} />
		<RankedBarChart
			title="Who reported the most losses"
			description="Organizations that pay benefits, collect taxes or own much equipment have the most to lose."
			data={data.losses_by}
		/>
	</Fold>
	<Browse
		title="Debts given up, by organization and law"
		remote={{ count: data.written_off_rows, load: () => loadFile(from(), 'federal_finances/written_off') }}
		columns={writtenOff}
		searchLabel="Search organization, law or year"
	/>
	<Browse
		title="Losses, by organization and kind"
		remote={{ count: data.losses_rows, load: () => loadFile(from(), 'federal_finances/losses') }}
		columns={losses}
		searchLabel="Search organization, kind or year"
	/>
</Section>
