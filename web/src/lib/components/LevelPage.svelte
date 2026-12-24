<!-- Layout shared by the Federal, Ontario and Toronto pages. -->
<script lang="ts">
	import BudgetVsActualBars from '#lib/charts/BudgetVsActualBars.svelte';
	import StackedAreaChart from '#lib/charts/StackedAreaChart.svelte';
	import TimeSeriesChart from '#lib/charts/TimeSeriesChart.svelte';
	import Treemap from '#lib/charts/Treemap.svelte';
	import { ELECTIONS } from '#lib/data/events.ts';
	import type { LoadResult } from '#lib/data/load.ts';
	import { SECTOR_LABEL } from '#lib/data/sectors.ts';
	import type { Level, LevelPageData, ProgramRow } from '#lib/data/types.ts';
	import DataTable, { type Column } from './DataTable.svelte';
	import PageShell from './PageShell.svelte';
	import Section from './Section.svelte';
	import StatRow from './StatRow.svelte';

	interface Props {
		level: Level;
		title: string;
		intro: string;
		/** "Departments", "Ministries" or "City divisions". */
		bodies: string;
		timelineNote: string;
		result: LoadResult<LevelPageData>;
	}
	let { level, title, intro, bodies, timelineNote, result }: Props = $props();

	const columns: Column<ProgramRow>[] = [
		{ key: 'organization', label: 'Organization', wide: true },
		{ key: 'program', label: 'Program', wide: true },
		{ key: 'sector', label: 'Sector', map: SECTOR_LABEL },
		{ key: 'fiscal_year', label: 'Year' },
		{ key: 'budget', label: 'Budget', format: 'cad_compact' },
		{ key: 'actual', label: 'Actual', format: 'cad_compact' },
		{ key: 'variance', label: 'Difference', format: 'percent' }
	];
</script>

<PageShell {title} {intro} {level} {result}>
	{#snippet children(d)}
		<StatRow stats={d.stats} />
		<TimeSeriesChart
			title="Total spending over time"
			description="{timelineNote} Dotted lines mark elections."
			data={d.spending_timeline}
			events={ELECTIONS[level]}
		/>
		<Section title="By sector" columns>
			<StackedAreaChart
				title="What the money is spent on"
				description="Each band is one sector’s part of total spending."
				data={d.sector_share}
			/>
			<TimeSeriesChart
				title="Spending in each sector"
				description="Per-person figures after inflation show whether a sector really grew."
				data={d.sector_spending}
				height={360}
			/>
		</Section>
		<Section title="By organization">
			<Treemap
				title="{bodies} by size"
				description="The larger the box, the more it spent. Colours show the sector, and smaller boxes inside are programs."
				data={d.organizations}
			/>
			<BudgetVsActualBars
				title="Budget and actual spending"
				description="Bars show what was spent, and the dark tick shows the budget. The percentage is how far spending landed from budget."
				data={d.budget_vs_actual}
			/>
		</Section>
		<Section title="All programs">
			<DataTable
				caption="{title} programs, budget and actual"
				{columns}
				rows={d.programs?.rows}
				totalRows={d.programs?.total_rows}
				sources={d.programs?.sources}
				searchLabel="Search programs"
			/>
		</Section>
	{/snippet}
</PageShell>
