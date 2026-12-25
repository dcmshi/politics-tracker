<script lang="ts">
	import DumbbellChart from '#lib/charts/DumbbellChart.svelte';
	import RankedBarChart from '#lib/charts/RankedBarChart.svelte';
	import SizeBandsChart from '#lib/charts/SizeBandsChart.svelte';
	import StackedAreaChart from '#lib/charts/StackedAreaChart.svelte';
	import StackedLineCharts from '#lib/charts/StackedLineCharts.svelte';
	import TimeSeriesChart from '#lib/charts/TimeSeriesChart.svelte';
	import Browse from '#lib/components/Browse.svelte';
	import type { Column } from '#lib/components/DataTable.svelte';
	import LevelFilter from '#lib/components/LevelFilter.svelte';
	import PageShell from '#lib/components/PageShell.svelte';
	import Section from '#lib/components/Section.svelte';
	import { filterRows, levelsIn } from '#lib/data/levels.ts';
	import { loadFile } from '#lib/data/load.ts';
	import { METHOD_LABEL } from '#lib/data/methods.ts';
	import type { BatchProgramRow, ContractOrgRow, ContractRow, GrantRow, GrowthRow, Level, PossibleDuplicateRow, SmallContractRow } from '#lib/data/types.ts';
	let { data } = $props();

	let level = $state<Level | 'all'>('all');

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
			map: METHOD_LABEL
		},
		{ key: 'number_of_bids', label: 'Bids', format: 'count' },
		{ key: 'possible_duplicate_of', label: 'May be the same as', optional: true }
	];
	const organizationColumns: Column<ContractOrgRow>[] = [
		{ key: 'organization', label: 'Organization', wide: true },
		{ key: 'level', label: 'Government', format: 'level' },
		{ key: 'contracts', label: 'Contracts', format: 'count' },
		{ key: 'value', label: 'Value', format: 'cad' },
		{ key: 'non_competitive_share', label: 'Without competition, by value', format: 'percent' },
		{ key: 'non_competitive_share_by_count', label: 'By number', format: 'percent' },
		{ key: 'advance_notice_share', label: 'After an advance notice, by value', format: 'percent' },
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
	const smallColumns: Column<SmallContractRow>[] = [
		{ key: 'organization', label: 'Organization', wide: true },
		{ key: 'fiscal_year', label: 'Year' },
		{ key: 'contracts', label: 'Purchases', format: 'count' },
		{ key: 'value', label: 'Value', format: 'cad' },
		{ key: 'card_share', label: 'On acquisition cards', format: 'percent' }
	];
	const grantColumns: Column<GrantRow>[] = [
		{ key: 'agreement_date', label: 'Date', format: 'date' },
		{ key: 'level', label: 'Government', format: 'level' },
		{ key: 'organization', label: 'Organization', wide: true },
		{ key: 'program', label: 'Program', wide: true },
		{ key: 'recipient', label: 'Recipient' },
		{ key: 'recipient_province', label: 'Province' },
		{ key: 'value', label: 'Value', format: 'cad' },
		{ key: 'possible_duplicate_of', label: 'May be the same as', optional: true }
	];
	const batchColumns: Column<BatchProgramRow>[] = [
		{ key: 'program', label: 'Program', wide: true },
		{ key: 'value', label: 'Value', format: 'cad' },
		{ key: 'organization', label: 'Department', wide: true },
		{ key: 'entries', label: 'Entries', format: 'count' },
		{ key: 'years', label: 'Years', wide: true }
	];
	const duplicateColumns: Column<PossibleDuplicateRow>[] = [
		{ key: 'kind', label: 'Kind', map: { grants: 'Grant', contracts: 'Contract' } },
		{ key: 'level', label: 'Government', format: 'level' },
		{ key: 'organization', label: 'Organization', wide: true },
		{ key: 'name', label: 'Recipient or vendor' },
		{ key: 'date', label: 'Starts or signed', format: 'date' },
		{ key: 'agreed', label: 'Amount they share', format: 'cad' },
		{ key: 'records', label: 'Records', format: 'count' },
		{ key: 'repeated', label: 'Counted beyond the largest', format: 'cad' },
		{ key: 'references', label: 'Publisher’s references', wide: true }
	];
</script>

<PageShell
	title="Contracts and grants"
	intro="Who governments buy from and who they fund. Federal contracts are published above $10,000."
	result={data.result}
>
	{#snippet lead(d)}
		<SizeBandsChart
			title="Federal contracts by size"
			description="Each size’s part of all contracts, and of all the money."
			data={d.size_bands}
		/>
	{/snippet}
	{#snippet children(d)}
		<Section title="Contracts by year">
			<TimeSeriesChart
				title="Contracts signed each year"
				description="Total dollars, at full value in the year they were signed. A single shipbuilding contract can move a year by billions."
				data={d.contracts_by_year}
			/>
		</Section>
		<Section title="How contracts are awarded" columns>
			<StackedLineCharts
				title="Contracts awarded without competition"
				description="Counting contracts gives a steadier picture than counting dollars. There can be good reasons to skip an open call, such as an emergency or a patent."
				panels={[
					{ label: 'By number of contracts', data: d.non_competitive_share_by_count },
					{ label: 'By value', data: d.non_competitive_share }
				]}
			/>
			<StackedAreaChart
				title="Federal contracts by award method"
				description="By number of contracts. After an advance notice, a supplier is named beforehand and others may object."
				data={d.count_by_method}
			/>
			<StackedAreaChart
				title="Federal contract value by award method"
				description="The same contracts by value. “Not stated” means the publisher did not record a method."
				data={d.value_by_method}
			/>
			<RankedBarChart
				title="Bids received on competitive federal contracts"
				description="How many suppliers made an offer. The hatched bar is set apart because those contracts give no number."
				data={d.bids_received}
			/>
		</Section>
		<Section
			title="The central buying department"
			intro="Public Services and Procurement Canada buys for many departments and publishes its own list of awards on CanadaBuys. It is a different source from the contracts above, with many of the same contracts in it, so its figures are never added to them."
			columns
		>
			<StackedLineCharts
				title="Central buying department’s contracts awarded without competition"
				description="By fiscal year of award. Each contract counts once, however often it was amended, at its value now. A few very large contracts can move the share by value a lot."
				panels={[
					{ label: 'By number of contracts', data: d.central_share_by_count },
					{ label: 'By value', data: d.central_share }
				]}
			/>
			<StackedAreaChart
				title="Central buying department’s contracts by award method"
				description="By number of contracts; choose “Number” to see how many there were each year. After an advance notice, a supplier is named beforehand and others may object."
				data={d.central_count_by_method}
			/>
		</Section>
		<Section title="Growth after award">
			<DumbbellChart
				title="Federal contracts that grew the most"
				description="The 20 largest increases among contracts that at least doubled, at award and now."
				data={d.growth_chart}
			/>
			<Browse
				title="Contracts that at least doubled"
				data={d.contract_growth}
				columns={growthColumns}
				searchLabel="Search vendor, organization or purpose"
			/>
		</Section>
		<Section title="Who receives the most" columns>
			<RankedBarChart title="Largest federal vendors" description="Total contract value." data={d.top_vendors} />
			<RankedBarChart title="Largest Toronto vendors" description="Total award value." data={d.top_vendors_toronto} />
			<TimeSeriesChart title="Toronto spending on consultants" description="Paid to outside consultants each year." data={d.consulting} level="toronto" />
		</Section>
		<Section title="Grants" columns>
			<TimeSeriesChart
				title="Grants agreed each year"
				description="Full value of grant agreements by the year they start."
				data={d.grants_by_year}
			/>
			<RankedBarChart title="Federal grants by department" description="Total grant value." data={d.grants_by_organization} />
			<RankedBarChart title="Largest federal grant recipients" description="Total grant value." data={d.top_recipients} />
			<div class="stack">
				<StackedAreaChart
					title="Paid to many recipients in one entry (batch reports)"
					description="Grants reported as one amount for everyone a program paid, by year and department. They are in every total of grants, and in no ranking of recipients."
					data={d.batch_reports}
					opens="amount"
				/>
				<Browse title="Batch reports by program" data={d.batch_programs} columns={batchColumns} searchLabel="Search department or program" />
			</div>
			<RankedBarChart title="Federal grants by program" description="Total grant value." data={d.grants_by_program} />
			<RankedBarChart title="Federal grants by type of recipient" description="Total grant value." data={d.grants_by_recipient_type} />
		</Section>
		<Section title="Records" intro="The filter applies to organizations, contracts and grants.">
			{#snippet filters()}<LevelFilter bind:value={level} levels={levelsIn(d.contracts?.rows)} />{/snippet}
			<Browse
				title="Organizations"
				data={d.organizations}
				rows={filterRows(d.organizations?.rows, level)}
				columns={organizationColumns}
				searchLabel="Search organization or vendor"
			/>
			<Browse
				title="Contracts"
				data={d.contracts}
				rows={filterRows(d.contracts?.rows, level)}
				columns={contractColumns}
				searchLabel="Search vendor, organization or purpose"
			/>
			<Browse title="Federal purchases of $10,000 or less" data={d.small_contracts} columns={smallColumns} searchLabel="Search organization" />
			<Browse title="Grants" data={d.grants} rows={filterRows(d.grants?.rows, level)} columns={grantColumns} searchLabel="Search recipient or program" />
		</Section>
		{#if d.record_lists.possible_duplicates}
			<Section
				title="Possibly listed twice"
				intro="Grants and contracts that share their organization, name, day and amount under different references. They may be one agreement listed twice, or separate ones that happen to match: nothing in the files says which. All of them are counted in the figures on this page."
			>
				<Browse
					title="Records that match another"
					remote={{ count: d.record_lists.possible_duplicates, load: () => loadFile({ sample: data.result.status === 'sample' }, 'contracts/possible_duplicates') }}
					columns={duplicateColumns}
					searchLabel="Search organization, name or reference"
				/>
			</Section>
		{/if}
	{/snippet}
</PageShell>
