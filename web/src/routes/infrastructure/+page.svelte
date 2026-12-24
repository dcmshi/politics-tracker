<script lang="ts">
	import ChartFrame from '#lib/charts/ChartFrame.svelte';
	import RankedBarChart from '#lib/charts/RankedBarChart.svelte';
	import ShareBarsChart from '#lib/charts/ShareBarsChart.svelte';
	import Browse from '#lib/components/Browse.svelte';
	import type { Column } from '#lib/components/DataTable.svelte';
	import LevelFilter from '#lib/components/LevelFilter.svelte';
	import MapView, { MAP_AREAS, type MapArea } from '#lib/components/MapView.svelte';
	import PageShell from '#lib/components/PageShell.svelte';
	import Section from '#lib/components/Section.svelte';
	import Segmented from '#lib/components/Segmented.svelte';
	import { filterRows, LEVELS, levelsIn } from '#lib/data/levels.ts';
	import { loadFile } from '#lib/data/load.ts';
	import type { Level, ProjectPoint, ProjectRow, ProjectTotalsRow } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	let { data } = $props();

	const page = $derived(data.result.data);
	const count = (n: number) => n.toLocaleString('en-CA');

	/** The government whose bars and list are shown. One at a time: their costs overlap. */
	let picked = $state<Level | 'all'>('all');
	const governments = $derived(levelsIn(page?.project_totals?.rows));
	const chosen = $derived(governments.find((l) => l === picked) ?? governments[0]);
	const totals = $derived(page?.project_totals?.rows.find((r) => r.level === chosen));
	const list = $derived.by(() => {
		const level = chosen;
		if (!level || !totals) return undefined;
		const sample = data.result.status === 'sample';
		return {
			count: totals.listed,
			load: async () => {
				const found = await loadFile({ sample }, 'infrastructure/*', level);
				return typeof found === 'string' ? found : found.projects;
			}
		};
	});

	let mapped = $state<Level | 'all'>('all');
	let view = $state<MapArea>('ontario');
	const points = $derived(filterRows(page?.project_map?.rows, mapped) ?? page?.project_map?.rows ?? []);
	const circles = $derived(
		points.map((p) => ({
			latitude: p.latitude,
			longitude: p.longitude,
			level: p.level,
			title: p.title,
			amount: p.total_cost,
			details: [`Total cost: ${fmt.cadFull(p.total_cost)}`, ...(p.category ? [p.category] : []), ...(p.status ? [`Status: ${p.status}`] : [])]
		}))
	);
	/** What each government's map leaves out, in words. */
	const coverage = $derived(
		(page?.project_totals?.rows ?? [])
			.map((r) => {
				const drawn = page?.project_map?.rows.filter((p) => p.level === r.level).length ?? 0;
				const all = `${count(r.projects)} ${LEVELS[r.level].label} projects`;
				if (!r.located) return `None of the ${all} has a published location, so none is on the map.`;
				return `${count(r.located)} of the ${all} have a published location${drawn < r.located ? `; the ${count(drawn)} costliest are drawn` : ''}.`;
			})
			.join(' ')
	);

	const columns: Column<ProjectRow>[] = [
		{ key: 'title', label: 'Project', wide: true },
		{ key: 'category', label: 'Category' },
		{ key: 'municipality', label: 'Municipality' },
		{ key: 'province', label: 'Province', optional: true },
		{ key: 'recipient', label: 'Recipient', optional: true },
		{ key: 'status', label: 'Status' },
		{ key: 'end_date', label: 'Expected or actual finish', format: 'date' },
		{ key: 'total_cost', label: 'Total cost', format: 'cad' },
		{ key: 'government_contribution', label: 'This government’s share', format: 'cad', optional: true }
	];
	const pointColumns: Column<ProjectPoint>[] = [
		{ key: 'title', label: 'Project', wide: true },
		{ key: 'level', label: 'Government', format: 'level' },
		{ key: 'category', label: 'Category' },
		{ key: 'municipality', label: 'Municipality' },
		{ key: 'status', label: 'Status' },
		{ key: 'total_cost', label: 'Total cost', format: 'cad' }
	];
	const totalsColumns: Column<ProjectTotalsRow>[] = [
		{ key: 'level', label: 'Government', format: 'level' },
		{ key: 'projects', label: 'Projects', format: 'count' },
		{ key: 'complete', label: 'Complete', format: 'count' },
		{ key: 'under_construction', label: 'Under construction', format: 'count' },
		{ key: 'planning', label: 'Planning', format: 'count' },
		{ key: 'other_status', label: 'Status not stated', format: 'count' },
		{ key: 'with_cost', label: 'With a published cost', format: 'count' },
		{ key: 'total_cost', label: 'Total published cost', format: 'cad' },
		{ key: 'government_contribution', label: 'This government’s share', format: 'cad', optional: true },
		{ key: 'located', label: 'With a location', format: 'count' },
		{ key: 'located_share', label: 'Share with a location', format: 'percent' },
		{ key: 'named_elsewhere', label: 'Also named on another list', format: 'count' }
	];
</script>

{#snippet government()}<LevelFilter bind:value={() => chosen ?? 'all', (v) => (picked = v)} levels={governments} all={false} />{/snippet}

<PageShell
	title="Infrastructure"
	intro="Projects funded by each government. One project can appear more than once when several governments pay for it."
	result={data.result}
>
	{#snippet lead(d)}
		<RankedBarChart
			title="The costliest projects"
			description="Total published cost, one government at a time."
			data={d.top_projects?.find((block) => block.level === chosen)}
			controls={government}
		/>
	{/snippet}
	{#snippet children(d)}
		<Section title="What each list holds">
			<ShareBarsChart
				title="How far along the projects are"
				description="Share of each government’s projects, by count and not by cost."
				data={d.project_totals}
				parts={[
					{ key: 'complete', label: 'Complete', tone: 'mark' },
					{ key: 'under_construction', label: 'Under construction', tone: 'dark' },
					{ key: 'planning', label: 'Planning', tone: 'grey' },
					{ key: 'other_status', label: 'Not stated', tone: 'light' }
				]}
				name={(r) => ({ label: LEVELS[r.level].label, note: `${count(r.projects)} projects` })}
				columns={totalsColumns}
			/>
			{#if list && chosen}
				<!-- The choice made here and at the top of the page is the same one. -->
				{@render government()}
				<Browse title="{LEVELS[chosen].label} infrastructure projects" remote={list} {columns} searchLabel="Search project or municipality" />
			{:else}
				<Browse title="Infrastructure projects" {columns} />
			{/if}
		</Section>
		<Section title="Map of projects">
			{#snippet filters()}<LevelFilter bind:value={mapped} levels={levelsIn(d.project_map?.rows)} />{/snippet}
			<ChartFrame
				title="Where the projects are"
				description={coverage || 'Projects with a published location.'}
				block={d.project_map}
				empty={!points.length}
				table={{ columns: pointColumns, rows: points }}
			>
				{#snippet controls()}
					<Segmented
						legend="Map area"
						bind:value={view}
						options={(Object.keys(MAP_AREAS) as MapArea[]).map((area) => ({ value: area, label: MAP_AREAS[area].label }))}
					/>
				{/snippet}
				<MapView label="Map of infrastructure projects. {coverage} Show table lists the same projects." points={circles} {view} />
			</ChartFrame>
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
