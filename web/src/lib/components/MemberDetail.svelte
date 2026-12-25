<!-- One MP or senator: what their office spent on, the largest lines of their reports, and what they declared. Chosen by name, never from a ranking. -->
<script lang="ts">
	import RankedBarChart from '#lib/charts/RankedBarChart.svelte';
	import { loadFile } from '#lib/data/load.ts';
	import type { DeclarationRow, MemberFileData, PersonRow, PurchaseRow, RankedBarData } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import Browse from './Browse.svelte';
	import { DECLARATIONS, PURCHASE_KINDS } from './Declarations.svelte';
	import type { Column } from './DataTable.svelte';
	import Select from './Select.svelte';

	interface Props {
		people: PersonRow[];
		/** File of the chosen member. */
		member: string | null;
		/** Changes who is chosen. */
		choose: (file: string | null) => void;
		sample: boolean;
	}
	let { people, member, choose, sample }: Props = $props();
	const id = $props.id();

	const listed = $derived(people.filter((p) => p.file));
	/** Two people can share a name, so the riding or the chamber goes with it. */
	const nameOf = (p: PersonRow) => `${p.name}, ${p.role === 'senator' ? 'senator' : (p.district ?? 'MP')}`;
	const person = $derived(listed.find((p) => p.file === member));
	let typed = $state('');

	let file = $state.raw<MemberFileData | string | null>(null);
	$effect(() => {
		const wanted = person?.file;
		file = null;
		if (!wanted) return;
		let stale = false;
		void loadFile({ sample }, 'politicians/members/*', wanted).then((found) => {
			if (!stale) file = found;
		});
		return () => {
			stale = true;
		};
	});
	const loaded = $derived(file && typeof file !== 'string' ? file : null);

	let picked = $state('');
	const years = $derived([...new Set(loaded?.purchases?.rows.map((r) => r.fiscal_year) ?? [])]);
	const year = $derived(years.includes(picked) ? picked : (years[0] ?? ''));
	const rows = $derived(loaded?.purchases?.rows.filter((r) => r.fiscal_year === year) ?? []);
	const chart: RankedBarData | null = $derived(
		loaded?.purchases
			? {
					headline: null,
					unit: 'cad',
					period_label: year,
					apart: null,
					sources: loaded.purchases.sources,
					rows: rows
						.filter((r) => r.amount > 0)
						.sort((a, b) => b.amount - a.amount)
						.map((r) => ({
							label: r.purchase,
							value: r.amount,
							level: null,
							note: `Middle ${loaded.role === 'mp' ? 'MP' : 'senator'}: ${fmt.cadCompact(r.middle)}${r.is_incomplete ? '; part of the year is missing' : ''}`
						}))
				}
			: null
	);

	const lines: Column<PurchaseRow>[] = [
		{ key: 'date', label: 'Date', format: 'date' },
		{ key: 'kind', label: 'Report', map: PURCHASE_KINDS },
		{ key: 'purpose', label: 'Purpose, as published', wide: true },
		{ key: 'supplier', label: 'Supplier', optional: true },
		{ key: 'amount', label: 'Amount', format: 'cad' },
		{ key: 'period_label', label: 'Reported in', sortKey: 'period_start' }
	];
	const declared: Column<DeclarationRow>[] = [
		{ key: 'disclosed_date', label: 'Published', format: 'date' },
		{ key: 'kind', label: 'What', map: DECLARATIONS },
		{ key: 'given_by', label: 'From, if an organization', wide: true, optional: true },
		{ key: 'place', label: 'Place', optional: true },
		{ key: 'start_date', label: 'From day', format: 'date', optional: true },
		{ key: 'end_date', label: 'To day', format: 'date', optional: true },
		{ key: 'remark', label: 'Remark', optional: true },
		{ key: 'penalty', label: 'Penalty', format: 'cad', optional: true }
	];
</script>

<label for="{id}-m">
	<span>MP or senator</span>
	<input
		id="{id}-m"
		type="search"
		list="{id}-list"
		placeholder="Type a name or riding"
		bind:value={typed}
		onchange={() => {
			const asked = typed.trim().toLowerCase();
			const hits = listed.filter((p) => nameOf(p).toLowerCase().includes(asked));
			const hit = hits.find((p) => nameOf(p).toLowerCase() === asked) ?? (hits.length === 1 ? hits[0] : undefined);
			if (asked && hit) {
				choose(hit.file);
				typed = '';
			}
		}}
	/>
	<datalist id="{id}-list">{#each listed as p (p.file)}<option value={nameOf(p)}></option>{/each}</datalist>
</label>

{#if person}
	<h3>{person.name}</h3>
	<p>
		{[person.role === 'senator' ? 'Senator' : 'MP', person.party, person.district].filter(Boolean).join(', ')}. The amounts are what the office spent under the rules of the {person.role === 'senator' ? 'Senate' : 'House of Commons'}. The
		{person.role === 'senator' ? 'lists do' : 'lists below, of purchases and of declarations, are about different things and do'} not show that anything was improper.
		<button class="btn" onclick={() => choose(null)}>Clear</button>
	</p>
	{#if typeof file === 'string'}
		<p role="alert">The figures did not load: {file}. Try reloading the page.</p>
	{:else if !loaded}
		<p role="status">Loading…</p>
	{:else}
		{#if chart?.rows.length}
			<RankedBarChart
				title="What the office of {person.name} spent on"
				description="{person.role === 'senator' ? 'Trips and events, as itemized' : 'Travel, hospitality and purchases. Staff pay is not in it'}. Under each name, the same for the member in the middle."
				data={chart}
			>
				{#snippet controls()}<Select label="Year" bind:value={() => year, (v) => (picked = v)} options={years.map((y) => ({ value: y, label: y }))} />{/snippet}
			</RankedBarChart>
		{/if}
		{#if loaded.largest}<Browse title="Largest lines of their reports" data={loaded.largest} columns={lines} searchLabel="Search purpose or supplier" />{/if}
		{#if loaded.declarations?.rows.some((r) => r.kind === 'penalty')}
			<p>A penalty in this list is for a report to the commissioner that was late or left something out. It is not a finding that anyone gained from a conflict of interest.</p>
		{/if}
		{#if loaded.declarations}<Browse title="What they declared to the ethics commissioner" data={loaded.declarations} columns={declared} searchLabel="Search kind or organization" />{/if}
	{/if}
{:else if member}
	<p>No file is held for this address. Type a name above.</p>
{/if}

<style>
	label span {
		display: block;
		font-size: var(--text-xs);
		font-weight: 550;
		margin-bottom: var(--s1);
	}
	input {
		width: min(22rem, 100%);
	}
	p {
		font-size: var(--text-sm);
		max-width: 80ch;
	}
</style>
