<!-- Ontario salary disclosure ("Sunshine List"), by sector, employer and job title. Never by person. -->
<script lang="ts">
	import LinePanels from '#lib/charts/LinePanels.svelte';
	import PayHistogram from '#lib/charts/PayHistogram.svelte';
	import RankedBarChart from '#lib/charts/RankedBarChart.svelte';
	import TimeSeriesChart from '#lib/charts/TimeSeriesChart.svelte';
	import type { PublicSalariesData, SalaryEmployerRow, SalaryJobRow, SalarySectorRow } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import Browse from './Browse.svelte';
	import type { Column } from './DataTable.svelte';
	import Section from './Section.svelte';
	import StatRow from './StatRow.svelte';
	let { data }: { data: PublicSalariesData } = $props();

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
		{ key: 'average_salary_real', label: `Average in ${data.real_base_year} dollars`, format: 'cad' }
	]);
</script>

<Section
	title="Public sector pay over $100,000"
	intro="Every public employee paid $100,000 or more is listed by law. The line was set in 1996 and has never moved. In {data.real_base_year} dollars it would be {fmt.cadFull(
		data.threshold_today
	)}."
>
	<StatRow stats={data.stats} />
	<PayHistogram
		title="How much people on the list are paid"
		description="People per $10,000 of pay, no names. Move the slider to see the line after inflation in another year."
		data={data.pay_distribution}
	/>
	<TimeSeriesChart
		title="People on the list"
		description="Everyone listed, and only those paid above the original line after inflation."
		data={data.headcount}
	/>
	<LinePanels title="People on the list by sector" description="The eight largest groups of employers." data={data.headcount_by_sector} />
	<RankedBarChart title="Employers with the most people listed" description="Large employers have more people on the list." data={data.top_employers} />
	<Browse title="Pay by employer, {data.latest_year}" data={data.employers} columns={employers} searchLabel="Search employer or sector" />
	<Browse title="Pay by job title, {data.latest_year}" data={data.job_titles} columns={jobs} searchLabel="Search job title or sector" />
	<Browse title="Pay by sector and year" data={data.by_sector} columns={sectors} searchLabel="Search sector or year" />
</Section>
