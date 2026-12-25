<!-- What federal tax measures cost. Never a total: the estimates cannot be added up. -->
<script lang="ts">
	import LinePanels from '#lib/charts/LinePanels.svelte';
	import RankedBarChart from '#lib/charts/RankedBarChart.svelte';
	import { loadFile } from '#lib/data/load.ts';
	import { usePage } from '#lib/data/page-context.ts';
	import type { TaxMeasureRow, TaxMeasuresData } from '#lib/data/types.ts';
	import Browse from './Browse.svelte';
	import type { Column } from './DataTable.svelte';
	import Fold from './Fold.svelte';
	import Section from './Section.svelte';
	let { data }: { data: TaxMeasuresData } = $props();
	const page = usePage();

	const columns: Column<TaxMeasureRow>[] = [
		{ key: 'measure', label: 'Tax measure', wide: true },
		{ key: 'group', label: 'Kind', wide: true },
		{ key: 'estimate_year', label: 'Tax year' },
		{ key: 'estimate', label: 'Estimated cost', format: 'cad' },
		{ key: 'projection_year', label: 'Projected for' },
		{ key: 'projection', label: 'Projected cost', format: 'cad' }
	];
</script>

<Section title="What tax measures cost" intro="Credits, deductions and exemptions lower the tax some people and companies pay. The finance ministry estimates what each one costs the government. None of it is spending, unless the list says so.">
	<RankedBarChart title="The costliest tax measures" description="Tax the government would have collected without the measure, if nothing else changed." data={data.largest} />
	<Fold title="Over the years" hint="The largest tax measures since the first year published, with projections">
		<LinePanels title="The largest tax measures over the years" description="Dollars of each year. The shaded years are projections." data={data.over_time} />
	</Fold>
	<Browse
		title="Every tax measure with an estimate"
		remote={{ count: data.rows, load: () => loadFile({ sample: page.sample() }, 'federal_finances/tax_measures') }}
		{columns}
		searchLabel="Search tax measure"
	/>
</Section>
