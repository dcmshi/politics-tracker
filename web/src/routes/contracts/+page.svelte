<script lang="ts">
	import RankedBarChart from '#lib/charts/RankedBarChart.svelte';
	import StackedAreaChart from '#lib/charts/StackedAreaChart.svelte';
	import TimeSeriesChart from '#lib/charts/TimeSeriesChart.svelte';
	import DataTable, { type Column } from '#lib/components/DataTable.svelte';
	import LevelFilter from '#lib/components/LevelFilter.svelte';
	import PageShell from '#lib/components/PageShell.svelte';
	import Section from '#lib/components/Section.svelte';
	import StatRow from '#lib/components/StatRow.svelte';
	import type { ContractRow, GrantRow, Level } from '#lib/data/types.ts';
	let { data } = $props();

	let level = $state<Level | 'all'>('all');
	const pick = <R extends { level: Level }>(rows: R[] | undefined, l: Level | 'all') =>
		l === 'all' ? rows : rows?.filter((r) => r.level === l);

	const contractColumns: Column<ContractRow>[] = [
		{ key: 'contract_date', label: 'Date', format: 'date' },
		{ key: 'level', label: 'Government', format: 'level' },
		{ key: 'organization', label: 'Organization', wide: true },
		{ key: 'vendor', label: 'Vendor' },
		{ key: 'description', label: 'For', wide: true },
		{ key: 'original_value', label: 'Value at award', format: 'cad' },
		{ key: 'value', label: 'Value now', format: 'cad' },
		{
			key: 'procurement_method',
			label: 'How awarded',
			map: { competitive: 'Competitive', non_competitive: 'Non-competitive', unknown: 'Not stated' }
		},
		{ key: 'number_of_bids', label: 'Bids', format: 'count' }
	];
	const grantColumns: Column<GrantRow>[] = [
		{ key: 'agreement_date', label: 'Date', format: 'date' },
		{ key: 'level', label: 'Government', format: 'level' },
		{ key: 'organization', label: 'Organization', wide: true },
		{ key: 'program', label: 'Program', wide: true },
		{ key: 'recipient', label: 'Recipient' },
		{ key: 'recipient_province', label: 'Province' },
		{ key: 'value', label: 'Value', format: 'cad' }
	];
</script>

<PageShell
	title="Contracts and grants"
	intro="Who governments buy from and who they fund. Federal contracts are published above $10,000."
	result={data.result}
>
	{#snippet children(d)}
		<StatRow stats={d.stats} />
		<Section title="How contracts are awarded" columns>
			<TimeSeriesChart
				title="Contract value awarded without competition"
				description="Share of contract value that went to a single supplier with no open call. There can be good reasons, such as an emergency or a patent."
				data={d.non_competitive_share}
			/>
			<StackedAreaChart
				title="Contract value by award method"
				description="“Not stated” means the publisher did not record a method."
				data={d.value_by_method}
			/>
		</Section>
		<Section title="Who receives the most" columns>
			<RankedBarChart title="Largest vendors" description="Total contract value." data={d.top_vendors} />
			<RankedBarChart title="Largest grant recipients" description="Total grant value." data={d.top_recipients} />
		</Section>
		<Section title="Records" intro="The filter applies to both tables below.">
			{#snippet filters()}<LevelFilter bind:value={level} />{/snippet}
			<div>
				<h3>Contracts</h3>
				<DataTable
					caption="Contracts"
					columns={contractColumns}
					rows={pick(d.contracts?.rows, level)}
					totalRows={d.contracts?.total_rows}
					sources={d.contracts?.sources}
					searchLabel="Search vendor, organization or purpose"
				/>
			</div>
			<div>
				<h3>Grants</h3>
				<DataTable
					caption="Grants"
					columns={grantColumns}
					rows={pick(d.grants?.rows, level)}
					totalRows={d.grants?.total_rows}
					sources={d.grants?.sources}
					searchLabel="Search recipient or program"
				/>
			</div>
		</Section>
	{/snippet}
</PageShell>

<style>
	h3 {
		margin-bottom: var(--s3);
	}
</style>
