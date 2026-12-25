<!-- What Ontario's school boards planned and spent, by school year. -->
<script lang="ts">
	import BudgetVsActualBars from '#lib/charts/BudgetVsActualBars.svelte';
	import TimeSeriesChart from '#lib/charts/TimeSeriesChart.svelte';
	import { loadFile } from '#lib/data/load.ts';
	import { usePage } from '#lib/data/page-context.ts';
	import type { SchoolBoardRow, SchoolBoardsData } from '#lib/data/types.ts';
	import Browse from './Browse.svelte';
	import type { Column } from './DataTable.svelte';
	import Fold from './Fold.svelte';
	import Section from './Section.svelte';
	let { data }: { data: SchoolBoardsData } = $props();
	const page = usePage();

	const columns: Column<SchoolBoardRow>[] = [
		{ key: 'fiscal_year', label: 'School year' },
		{ key: 'board', label: 'School board', wide: true },
		{ key: 'budget', label: 'Planned at start', format: 'cad' },
		{ key: 'spent', label: 'Spent', format: 'cad' },
		{ key: 'difference', label: 'Difference', format: 'cad' },
		{ key: 'gap_share', label: 'Difference, %', format: 'percent' },
		{ key: 'revenue_difference', label: 'Taken in above plan', format: 'cad' },
		{ key: 'administration', label: 'Of which administration', format: 'cad' },
		{ key: 'surplus', label: 'Revenue less spending', format: 'cad' }
	];
</script>

<Section title="School boards" intro="Boards run Ontario’s public schools, mostly with money from the Province, so this is the same money as in the Province’s own figures, one step later. School years run from September to August.">
	<TimeSeriesChart title="What school boards planned and spent" description="All boards together, dollars of each year." data={data.total} />
	<TimeSeriesChart
		title="Whether more money came in for it"
		description="What all boards together spent above their plans, and what they took in above them. Where the lines meet, the extra spending was paid for."
		data={data.funded}
		height={260}
	/>
	<Fold title="The largest boards" hint="How far each landed from its plan">
		<BudgetVsActualBars title="The largest school boards against their plans" data={data.largest} />
	</Fold>
	<Browse
		title="Every school board by year"
		remote={{ count: data.rows, load: () => loadFile({ sample: page.sample() }, 'ontario/school_boards') }}
		{columns}
		searchLabel="Search school board or year"
	/>
</Section>
