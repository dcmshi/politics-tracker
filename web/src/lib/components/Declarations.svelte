<!-- What MPs and ministers have to declare in public, and the penalties of all office-holders by kind of office: counts, with trips by name in a list. -->
<script module lang="ts">
	import type { DeclarationKind, PurchaseRow } from '#lib/data/types.ts';

	export const DECLARATIONS: Record<DeclarationKind, string> = {
		gift: 'Gift',
		sponsored_travel: 'Trip paid by someone else',
		travel: 'Flight on a private or chartered aircraft',
		recusal: 'Stepped aside from a decision',
		agreed_measure: 'Measure agreed to avoid a conflict',
		order: 'Compliance order',
		// The reason is part of the name: beside a member's, the word alone would read as a finding about a conflict.
		penalty: 'Penalty for not reporting in time',
		report: 'Report by the commissioner',
		exemption: 'Exemption'
	};
	export const PURCHASE_KINDS: Record<PurchaseRow['kind'], string> = { travel: 'Travel', hospitality: 'Hospitality', contract: 'Contracts' };
</script>

<script lang="ts">
	import LinePanels from '#lib/charts/LinePanels.svelte';
	import RankedBarChart from '#lib/charts/RankedBarChart.svelte';
	import { loadFile } from '#lib/data/load.ts';
	import type { PoliticiansData, TripRow } from '#lib/data/types.ts';
	import Browse from './Browse.svelte';
	import type { Column } from './DataTable.svelte';

	let { data, sample }: { data: PoliticiansData; sample: boolean } = $props();

	const trips: Column<TripRow>[] = [
		{ key: 'start_date', label: 'Left', format: 'date' },
		{ key: 'end_date', label: 'Returned', format: 'date' },
		{ key: 'name', label: 'MP' },
		{ key: 'place', label: 'Where', wide: true },
		{ key: 'sponsor', label: 'Paid by, if an organization', wide: true },
		{ key: 'disclosed_date', label: 'Declared', format: 'date' }
	];
</script>

<LinePanels
	title="Gifts, trips and other declarations"
	description="Declarations of MPs and ministers in the federal ethics registry, by year of publication. Gifts and trips are published without a dollar value."
	data={data.declarations_by_kind}
	own
/>
<Browse
	title="Trips of MPs that someone else paid for"
	remote={data.record_lists.trips ? { count: data.record_lists.trips, load: () => loadFile({ sample }, 'politicians/trips') } : undefined}
	columns={trips}
	searchLabel="Search MP, place or organization"
/>
<RankedBarChart
	title="Penalties and compliance orders by kind of office"
	description="Penalties under the Conflict of Interest Act, which covers ministers, their staff and people the government appoints. Nobody is named."
	data={data.penalties_by_office}
/>
