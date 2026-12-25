<!-- The books of companies the federal government owns: costs, result, and what they get from it. -->
<script lang="ts">
	import LinePanels from '#lib/charts/LinePanels.svelte';
	import RankedBarChart from '#lib/charts/RankedBarChart.svelte';
	import { loadFile } from '#lib/data/load.ts';
	import { usePage } from '#lib/data/page-context.ts';
	import type { CrownCorporationRow, CrownCorporationsData } from '#lib/data/types.ts';
	import Browse from './Browse.svelte';
	import type { Column } from './DataTable.svelte';
	import Fold from './Fold.svelte';
	import Section from './Section.svelte';
	let { data }: { data: CrownCorporationsData } = $props();
	const page = usePage();

	const columns: Column<CrownCorporationRow>[] = [
		{ key: 'fiscal_year', label: 'Year' },
		{ key: 'organization', label: 'Corporation', wide: true },
		{ key: 'is_self_supporting', label: 'Self-supporting', format: 'yes_no' },
		{ key: 'from_others', label: 'Earned from others', format: 'cad' },
		{ key: 'from_government', label: 'From the government', format: 'cad' },
		{ key: 'expenses', label: 'Costs', format: 'cad' },
		{ key: 'net_income', label: 'Net income', format: 'cad' },
		{ key: 'dividends', label: 'Paid to its owner', format: 'cad' }
	];
</script>

<Section title="Crown corporations" intro="Companies the federal government owns. Only what they get from it, or pay to it, is public money: their other income comes from customers.">
	<RankedBarChart title="The largest Crown corporations" description="By costs of the year, with the result and what came from the government and its other bodies. The result of a corporation that lives on public money includes that money." data={data.largest} />
	<Fold title="Over the years" hint="Net income of the largest">
		<LinePanels title="Net income of the largest" description="Below zero is a loss. Dollars of each year, each corporation on a scale of its own." data={data.results} own />
	</Fold>
	<Browse
		title="Every Crown corporation by year"
		remote={{ count: data.rows, load: () => loadFile({ sample: page.sample() }, 'federal_finances/crown_corporations') }}
		{columns}
		searchLabel="Search corporation or year"
	/>
</Section>
