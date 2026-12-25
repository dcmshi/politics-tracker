<!-- What MPs' and senators' offices bought, and what Ontario's ministries paid for travel and meals: the lines behind the totals. -->
<script lang="ts">
	import LinePanels from '#lib/charts/LinePanels.svelte';
	import RankedBarChart from '#lib/charts/RankedBarChart.svelte';
	import StackedAreaChart from '#lib/charts/StackedAreaChart.svelte';
	import { loadFile } from '#lib/data/load.ts';
	import type { LargestPurchaseRow, MinisterClaimsRow, MinistryClaimsRow, PoliticiansData, SenateContractRow } from '#lib/data/types.ts';
	import Browse from './Browse.svelte';
	import type { Column } from './DataTable.svelte';
	import { PURCHASE_KINDS } from './Declarations.svelte';

	let { data, sample }: { data: PoliticiansData; sample: boolean } = $props();

	const ROLES = { minister: 'Minister', parliamentary_assistant: 'Parliamentary assistant', staff: 'Minister’s staff', other: 'Parliamentary assistant’s staff', official: 'Senior public servants' };
	const largest: Column<LargestPurchaseRow>[] = [
		{ key: 'purpose', label: 'Purpose, as published', wide: true },
		{ key: 'amount', label: 'Amount', format: 'cad' },
		{ key: 'kind', label: 'Report', map: PURCHASE_KINDS },
		{ key: 'supplier', label: 'Supplier, if an organization', wide: true },
		{ key: 'name', label: 'Office of' },
		{ key: 'date', label: 'Date', format: 'date' },
		{ key: 'period_label', label: 'Reported in', sortKey: 'period_start' }
	];
	const contracts: Column<SenateContractRow>[] = [
		{ key: 'subject', label: 'For', wide: true },
		{ key: 'supplier', label: 'Supplier, if an organization', wide: true },
		{ key: 'current_value', label: 'Value now', format: 'cad' },
		{ key: 'original_value', label: 'Value at first', format: 'cad' },
		{ key: 'office', label: 'Office' },
		{ key: 'contract_period', label: 'Period', wide: true },
		{ key: 'last_listed', label: 'Last listed in' }
	];
	const ministries: Column<MinistryClaimsRow>[] = [
		{ key: 'fiscal_year', label: 'Year' },
		{ key: 'organization', label: 'Ministry', wide: true },
		{ key: 'role', label: 'Who', map: ROLES },
		{ key: 'travel', label: 'Travel and meals', format: 'cad' },
		{ key: 'hospitality', label: 'Hospitality', format: 'cad' },
		{ key: 'other', label: 'Other', format: 'cad' },
		{ key: 'total', label: 'Total', format: 'cad' }
	];
	const ministers: Column<MinisterClaimsRow>[] = [
		{ key: 'name', label: 'Name' },
		{ key: 'fiscal_year', label: 'Year' },
		{ key: 'role', label: 'Role', map: ROLES },
		{ key: 'ministry', label: 'Ministry', wide: true },
		{ key: 'travel', label: 'Travel and meals', format: 'cad' },
		{ key: 'hospitality', label: 'Hospitality', format: 'cad' },
		{ key: 'total', label: 'Total', format: 'cad' }
	];
	/** A list in politicians/, when it is there. */
	const remote = <K extends 'largest_purchases' | 'senate_contracts' | 'ontario_ministries' | 'ontario_ministers'>(name: K) => {
		const count = data.record_lists[name];
		return count ? { count, load: () => loadFile({ sample }, `politicians/${name}` as const) } : undefined;
	};
</script>

<RankedBarChart
	title="What MPs’ offices spent on"
	description="Every trip, event and invoice in members’ reports, sorted by purpose. Staff pay is not in it."
	data={data.purchases}
/>
<LinePanels title="What MPs’ offices spent on, quarter by quarter" description="All members together, in dollars of each quarter." data={data.purchases_over_time} />
<Browse title="Largest lines of MPs’ reports" remote={remote('largest_purchases')} columns={largest} searchLabel="Search purpose, supplier or MP" />
<RankedBarChart title="Trips and events senators itemized" description="Senators’ trips and hospitality, sorted by purpose." data={data.senate_purchases} />
<Browse title="Contracts of the Senate" remote={remote('senate_contracts')} columns={contracts} searchLabel="Search subject, supplier or senator" />
<StackedAreaChart
	title="Travel, meals and hospitality of Ontario’s ministries"
	description="Claims of ministers, parliamentary assistants, their staff and senior public servants, paid by the ministries."
	data={data.ontario_claims}
	opens="amount"
/>
<Browse title="Ontario’s claims by ministry" remote={remote('ontario_ministries')} columns={ministries} searchLabel="Search ministry or year" />
<Browse title="Ontario’s ministers and parliamentary assistants" remote={remote('ontario_ministers')} columns={ministers} searchLabel="Search name, ministry or year" />
