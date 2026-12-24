<script lang="ts">
	import ChartFrame from '#lib/charts/ChartFrame.svelte';
	import RankedBarChart from '#lib/charts/RankedBarChart.svelte';
	import Browse from '#lib/components/Browse.svelte';
	import type { Column } from '#lib/components/DataTable.svelte';
	import LevelFilter from '#lib/components/LevelFilter.svelte';
	import MapView, { MAP_AREAS, type MapArea } from '#lib/components/MapView.svelte';
	import PageShell from '#lib/components/PageShell.svelte';
	import Section from '#lib/components/Section.svelte';
	import Segmented from '#lib/components/Segmented.svelte';
	import { filterRows, levelsIn } from '#lib/data/levels.ts';
	import type { Level, ProjectRow } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	let { data } = $props();

	let level = $state<Level | 'all'>('all');
	let view = $state<MapArea>('ontario');
	const all = $derived(data.result.data?.projects?.rows);
	const projects = $derived(filterRows(all, level) ?? all);
	const points = $derived(
		(projects ?? []).flatMap((p) =>
			p.latitude === null || p.longitude === null
				? []
				: [
						{
							latitude: p.latitude,
							longitude: p.longitude,
							level: p.level,
							title: p.title,
							amount: p.total_cost,
							details: [
								`Total cost: ${fmt.cadFull(p.total_cost)}`,
								...(p.category ? [p.category] : []),
								...(p.status ? [`Status: ${p.status}`] : [])
							]
						}
					]
		)
	);
	const unmapped = $derived((projects?.length ?? 0) - points.length);

	const columns: Column<ProjectRow>[] = [
		{ key: 'title', label: 'Project', wide: true },
		{ key: 'level', label: 'Government', format: 'level' },
		{ key: 'category', label: 'Category' },
		{ key: 'municipality', label: 'Municipality' },
		{ key: 'status', label: 'Status' },
		{ key: 'end_date', label: 'Expected finish', format: 'date' },
		{ key: 'total_cost', label: 'Total cost', format: 'cad' },
		{ key: 'government_contribution', label: 'This government’s share', format: 'cad' }
	];
</script>

<PageShell
	title="Infrastructure"
	intro="Projects funded by each government. One project can appear more than once when several governments pay for it."
	result={data.result}
>
	{#snippet lead(d)}
		<RankedBarChart
			title="The costliest projects"
			description="Total published cost. Several of the largest have no location, so they are missing from the map below."
			data={d.top_projects}
		/>
	{/snippet}
	{#snippet children(d)}
		<Section title="Map of projects">
			{#snippet filters()}<LevelFilter bind:value={level} levels={levelsIn(d.projects?.rows)} />{/snippet}
			<ChartFrame
				title="Where the projects are"
				description={!d.projects
					? 'Projects with a published location.'
					: `${points.length.toLocaleString('en-CA')} projects on the map.${unmapped
						? ` ${unmapped.toLocaleString('en-CA')} more have no published location and appear only in the list.`
						: ''}`}
				block={d.projects}
			>
				{#snippet controls()}
					<Segmented
						legend="Map area"
						bind:value={view}
						options={(Object.keys(MAP_AREAS) as MapArea[]).map((area) => ({ value: area, label: MAP_AREAS[area].label }))}
					/>
				{/snippet}
				<MapView label="Map of infrastructure projects. The same projects are in the list below." {points} {view} />
			</ChartFrame>
			<Browse title="Infrastructure projects" data={d.projects} rows={filterRows(all, level)} {columns} searchLabel="Search project or municipality" />
		</Section>
		<Section title="Toronto, ward by ward">
			<RankedBarChart
				title="Planned capital spending by ward"
				description="The hatched bar is the part of the plan the City does not tie to any one ward."
				data={d.ward_capital}
			/>
		</Section>
	{/snippet}
</PageShell>
