<script lang="ts">
	import ChartFrame from '#lib/charts/ChartFrame.svelte';
	import DataTable, { type Column } from '#lib/components/DataTable.svelte';
	import LevelFilter from '#lib/components/LevelFilter.svelte';
	import MapView from '#lib/components/MapView.svelte';
	import PageShell from '#lib/components/PageShell.svelte';
	import Section from '#lib/components/Section.svelte';
	import Segmented from '#lib/components/Segmented.svelte';
	import StatRow from '#lib/components/StatRow.svelte';
	import type { AreaValue, Level, ProjectRow } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	let { data } = $props();

	let level = $state<Level | 'all'>('all');
	let view = $state<'canada' | 'ontario' | 'toronto'>('ontario');
	const projects = $derived(data.result.data?.projects?.rows.filter((p) => level === 'all' || p.level === level));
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
	const areaColumns: Column<AreaValue>[] = [
		{ key: 'code', label: 'Ward' },
		{ key: 'name', label: 'Name' },
		{ key: 'value', label: 'Planned spending', format: 'cad' }
	];
</script>

<PageShell
	title="Infrastructure map"
	intro="Projects funded by each government. One project can appear more than once when several governments pay for it."
	result={data.result}
>
	{#snippet children(d)}
		<StatRow stats={d.stats} />
		<Section title="Projects" intro="The filter applies to the map and the table.">
			{#snippet filters()}<LevelFilter bind:value={level} />{/snippet}
			<ChartFrame
				title="Where the projects are"
				description={!d.projects
					? 'Projects with a published location.'
					: `${points.length.toLocaleString('en-CA')} projects on the map.${unmapped
					? ` ${unmapped.toLocaleString('en-CA')} more have no published location and appear only in the table.`
					: ''}`}
				sources={d.projects?.sources}
				state={!d.projects ? 'missing' : 'ready'}
			>
				{#snippet controls()}
					<Segmented
						legend="Map area"
						bind:value={view}
						options={[
							{ value: 'canada', label: 'Canada' },
							{ value: 'ontario', label: 'Ontario' },
							{ value: 'toronto', label: 'Toronto' }
						]}
					/>
				{/snippet}
				<MapView label="Map of infrastructure projects. The same projects are in the table below." {points} {view} />
			</ChartFrame>
			<DataTable
				caption="Infrastructure projects"
				{columns}
				rows={projects}
				totalRows={d.projects?.total_rows}
				sources={d.projects?.sources}
				searchLabel="Search project or municipality"
			/>
		</Section>
		<Section title="Toronto, ward by ward">
			<ChartFrame
				title="Planned capital spending by ward"
				description="{d.ward_capital ? `${d.ward_capital.period_label}. ` : ''}City-wide projects are not tied to a ward and are left out."
				sources={d.ward_capital?.sources}
				state={!d.ward_capital ? 'missing' : d.ward_capital.areas.length ? 'ready' : 'empty'}
				table={{ columns: areaColumns, rows: d.ward_capital?.areas ?? [] }}
			>
				<MapView label="Map of Toronto wards shaded by planned capital spending." areas={d.ward_capital} view="toronto" height={420} />
			</ChartFrame>
		</Section>
	{/snippet}
</PageShell>
