<!-- Ontario salary disclosure ("Sunshine List"), by sector, employer and job title. Never by person. -->
<script lang="ts">
	import RankedBarChart from '#lib/charts/RankedBarChart.svelte';
	import TimeSeriesChart from '#lib/charts/TimeSeriesChart.svelte';
	import type { PublicSalariesData, SalaryEmployerRow, SalaryJobRow, SalarySectorRow } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import DataTable, { type Column } from './DataTable.svelte';
	import EmptyState from './EmptyState.svelte';
	import Section from './Section.svelte';
	import StatRow from './StatRow.svelte';
	let { data }: { data: PublicSalariesData | null } = $props();

	const employers: Column<SalaryEmployerRow>[] = [
		{ key: 'employer', label: 'Employer', wide: true },
		{ key: 'sector', label: 'Sector', wide: true },
		{ key: 'headcount', label: 'People listed', format: 'count' },
		{ key: 'total_salary', label: 'Total pay', format: 'cad' },
		{ key: 'average_salary', label: 'Average pay', format: 'cad' }
	];
	const jobs: Column<SalaryJobRow>[] = [
		{ key: 'job_title', label: 'Job title', wide: true },
		{ key: 'sector', label: 'Sector', wide: true },
		{ key: 'headcount', label: 'People listed', format: 'count' },
		{ key: 'average_salary', label: 'Average pay', format: 'cad' }
	];
	const sectors: Column<SalarySectorRow>[] = $derived([
		{ key: 'year', label: 'Year' },
		{ key: 'sector', label: 'Sector', wide: true },
		{ key: 'headcount', label: 'People listed', format: 'count' },
		{ key: 'total_salary', label: 'Total pay', format: 'cad' },
		{ key: 'average_salary', label: 'Average pay', format: 'cad' },
		{ key: 'average_salary_real', label: `Average in ${data?.real_base_year ?? ''} dollars`, format: 'cad' }
	]);
</script>

<Section
	title="Public sector pay over $100,000"
	intro={data
		? `Ontario lists every public employee paid $100,000 or more. That line was set in 1996 and has never moved. In ${data.real_base_year} dollars it would be ${fmt.cadFull(data.threshold_today)}, so much of the growth in names is inflation.`
		: undefined}
>
	{#if data}
		<StatRow stats={data.stats} />
		<TimeSeriesChart
			title="People on the list"
			description="The second line counts only people paid above the original line after inflation. Gaps are years not loaded yet."
			data={data.headcount}
		/>
		<TimeSeriesChart title="People on the list by sector" description="The eight largest groups of employers." data={data.headcount_by_sector} />
		<RankedBarChart title="Employers with the most people listed" description="Large employers have more people on the list." data={data.top_employers} />
		<div>
			<h3>By employer, {data.latest_year}</h3>
			<DataTable
				caption="People paid $100,000 or more by employer, {data.latest_year}"
				columns={employers}
				rows={data.employers.rows}
				totalRows={data.employers.total_rows}
				sources={data.employers.sources}
				searchLabel="Search employer or sector"
			/>
		</div>
		<div>
			<h3>By job title, {data.latest_year}</h3>
			<DataTable
				caption="People paid $100,000 or more by job title, {data.latest_year}"
				columns={jobs}
				rows={data.job_titles.rows}
				totalRows={data.job_titles.total_rows}
				sources={data.job_titles.sources}
				searchLabel="Search job title or sector"
			/>
		</div>
		<div>
			<h3>By sector and year</h3>
			<DataTable
				caption="People paid $100,000 or more by sector and year"
				columns={sectors}
				rows={data.by_sector.rows}
				totalRows={data.by_sector.total_rows}
				sources={data.by_sector.sources}
				searchLabel="Search sector or year"
			/>
		</div>
	{:else}
		<EmptyState kind="missing" />
	{/if}
</Section>

<style>
	h3 {
		margin-bottom: var(--s3);
	}
</style>
