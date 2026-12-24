<script lang="ts">
	import RankedBarChart from '#lib/charts/RankedBarChart.svelte';
	import StackedAreaChart from '#lib/charts/StackedAreaChart.svelte';
	import TimeSeriesChart from '#lib/charts/TimeSeriesChart.svelte';
	import DataTable, { type Column } from '#lib/components/DataTable.svelte';
	import LevelFilter from '#lib/components/LevelFilter.svelte';
	import Notes from '#lib/components/Notes.svelte';
	import PageShell from '#lib/components/PageShell.svelte';
	import Section from '#lib/components/Section.svelte';
	import StatRow from '#lib/components/StatRow.svelte';
	import type { ContractOrgRow, ContractRow, GrantRow, GrowthRow, Level } from '#lib/data/types.ts';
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
	const organizationColumns: Column<ContractOrgRow>[] = [
		{ key: 'organization', label: 'Organization', wide: true },
		{ key: 'level', label: 'Government', format: 'level' },
		{ key: 'contracts', label: 'Contracts', format: 'count' },
		{ key: 'value', label: 'Value', format: 'cad' },
		{ key: 'non_competitive_share', label: 'Without competition, by value', format: 'percent' },
		{ key: 'non_competitive_share_by_count', label: 'By number', format: 'percent' },
		{ key: 'top3_vendor_share', label: 'Held by top 3 vendors', format: 'percent' },
		{ key: 'top_vendor', label: 'Largest vendor' },
		{ key: 'growth', label: 'Growth after award', format: 'percent' }
	];
	const growthColumns: Column<GrowthRow>[] = [
		{ key: 'contract_date', label: 'Date', format: 'date' },
		{ key: 'organization', label: 'Organization', wide: true },
		{ key: 'vendor', label: 'Vendor' },
		{ key: 'description', label: 'For', wide: true },
		{ key: 'original_value', label: 'Value at award', format: 'cad' },
		{ key: 'value', label: 'Value now', format: 'cad' },
		{ key: 'increase', label: 'Increase', format: 'cad' },
		{ key: 'growth', label: 'Growth', format: 'percent' }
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
		<Notes notes={d.notes} />
		<TimeSeriesChart
			title="Contracts signed each year"
			description="Full value of contracts by the year they were signed. A single shipbuilding contract can move a year by billions."
			data={d.contracts_by_year}
		/>
		<Section title="How contracts are awarded" columns>
			<TimeSeriesChart
				title="Contract value awarded without competition"
				description="Share of contract value awarded with no open call. There can be good reasons, such as an emergency or a patent."
				data={d.non_competitive_share}
			/>
			<StackedAreaChart
				title="Federal contract value by award method"
				description="“Not stated” means the publisher did not record a method."
				data={d.value_by_method}
			/>
			<RankedBarChart
				title="Bids received on competitive federal contracts"
				description="How many suppliers made an offer."
				data={d.bids_received}
			/>
		</Section>
		<Section title="Who receives the most" columns>
			<RankedBarChart title="Largest federal vendors" description="Total contract value." data={d.top_vendors} />
			<RankedBarChart title="Largest Toronto vendors" description="Total award value." data={d.top_vendors_toronto} />
		</Section>
		<Section title="Contracts by organization">
			<DataTable
				caption="Contracts by organization"
				columns={organizationColumns}
				rows={d.organizations?.rows}
				totalRows={d.organizations?.total_rows}
				sources={d.organizations?.sources}
				searchLabel="Search organization or vendor"
			/>
		</Section>
		<Section title="Contracts that grew the most after award">
			<DataTable
				caption="Federal contracts that at least doubled after award"
				columns={growthColumns}
				rows={d.contract_growth?.rows}
				totalRows={d.contract_growth?.total_rows}
				sources={d.contract_growth?.sources}
				searchLabel="Search vendor, organization or purpose"
			/>
		</Section>
		<TimeSeriesChart title="Toronto spending on consultants" description="Paid to outside consultants each year." data={d.consulting} />
		<Section title="Grants" columns>
			<TimeSeriesChart
				title="Grants agreed each year"
				description="Full value of grant agreements by the year they start. Federal records before about 2018 are incomplete."
				data={d.grants_by_year}
			/>
			<RankedBarChart title="Largest federal grant recipients" description="Total grant value." data={d.top_recipients} />
			<RankedBarChart title="Federal grants by department" description="Total grant value." data={d.grants_by_organization} />
			<RankedBarChart title="Federal grants by program" description="Total grant value." data={d.grants_by_program} />
			<RankedBarChart title="Federal grants by type of recipient" description="Total grant value." data={d.grants_by_recipient_type} />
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
