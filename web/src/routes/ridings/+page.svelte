<script lang="ts">
	import { resolve } from '$app/paths';
	import ChartFrame from '#lib/charts/ChartFrame.svelte';
	import Columns from '#lib/charts/marks/Columns.svelte';
	import ShareBarsChart from '#lib/charts/ShareBarsChart.svelte';
	import DataTable, { type Column } from '#lib/components/DataTable.svelte';
	import BesideNotes from '#lib/components/BesideNotes.svelte';
	import EmptyState from '#lib/components/EmptyState.svelte';
	import PageShell from '#lib/components/PageShell.svelte';
	import Section from '#lib/components/Section.svelte';
	import Select from '#lib/components/Select.svelte';
	import { Query } from '#lib/data/query.svelte.ts';
	import * as fmt from '#lib/design/format.ts';
	let { data } = $props();
	const query = new Query();

	const page = $derived(data.result.data);
	const ridings = $derived(page?.ridings ?? []);
	const years = $derived(page?.years ?? []);
	const year = $derived(years.find((y) => y.fiscal_year === query.get('year')) ?? years.findLast((y) => y.complete) ?? years.at(-1));
	const unfinished = $derived(new Set(years.filter((y) => !y.complete).map((y) => y.fiscal_year)));
	const count = (n: number) => n.toLocaleString('en-CA');

	const rows = $derived(
		ridings.flatMap((r) =>
			r.years.map((y) => ({
				id: r.id,
				riding: r.name,
				province: r.province,
				fiscal_year: y.fiscal_year,
				member: r.members[y.member].name,
				party: r.members[y.member].party,
				grants: y.grants,
				value: y.value,
				largest_recipient: y.largest_recipient,
				largest_share: y.value > 0 && y.largest_value !== null ? y.largest_value / y.value : null
			}))
		)
	);
	type Row = (typeof rows)[number];
	const inYear = $derived(rows.filter((r) => r.fiscal_year === year?.fiscal_year));
	const held: Column<Row>[] = [
		{ key: 'member', label: 'MP that day' },
		{ key: 'party', label: 'Party' },
		{ key: 'grants', label: 'Grants', format: 'count' },
		{ key: 'value', label: 'Value agreed', format: 'cad' },
		{ key: 'largest_recipient', label: 'Largest recipient', wide: true },
		{ key: 'largest_share', label: 'Its part of the value', format: 'percent' }
	];

	const riding = $derived(ridings.find((r) => r.id === query.get('riding')) ?? ridings.find((r) => r.years.length));
	const own = $derived(rows.filter((r) => r.id === riding?.id));
	/** e.g. "Ann Early (Liberal) from Oct 2015": who the columns belong to. */
	const holders = $derived((riding?.members ?? []).map((m) => `${m.name}${m.party ? ` (${m.party})` : ''}, ${fmt.date(m.start_date)} to ${m.end_date ? fmt.date(m.end_date) : 'now'}`));
	let typed = $state('');
	const id = $props.id();
</script>

<PageShell
	title="Grants by riding"
	intro="Federal grants and contributions by the riding their recipient is based in, with the member of Parliament who held it on the day of the agreement."
	result={data.result}
>
	{#snippet lead(d)}
		<ShareBarsChart
			title="How many grants can be tied to a riding"
			description="Share of the federal grants agreed in each fiscal year, by number."
			data={d.coverage}
			parts={[
				{ key: 'linked', label: 'Tied to a riding and its member', tone: 'mark' },
				{ key: 'no_riding_stated', label: 'No riding stated', tone: 'grey' },
				{ key: 'not_matched', label: 'Riding or date not matched', tone: 'light' }
			]}
			name={(r) => ({ label: r.fiscal_year, note: unfinished.has(r.fiscal_year) ? 'not finished' : undefined })}
			columns={[
				{ key: 'fiscal_year', label: 'Year' },
				{ key: 'linked', label: 'Tied to a riding', format: 'count' },
				{ key: 'no_riding_stated', label: 'No riding stated', format: 'count' },
				{ key: 'not_matched', label: 'Not matched', format: 'count' }
			]}
		/>
	{/snippet}
	{#snippet children(d)}
		{#if !riding || !year}
			<EmptyState kind="missing" />
		{:else}
			<Section title="One riding, year by year">
				<ChartFrame
					title="Grants to recipients based in {riding.name}"
					description="Whole value agreed in each fiscal year. How many grants state a riding changes every year, so do not read this as a trend."
					block={{ sources: d.sources }}
					empty={!own.length}
					table={{ columns: [{ key: 'fiscal_year', label: 'Year' }, ...held], rows: own }}
				>
					{#snippet controls()}
						<label for="{id}-r">
							<span class="visually-hidden">Riding</span>
							<input
								id="{id}-r"
								type="search"
								list="{id}-list"
								placeholder="Type a riding"
								bind:value={typed}
								onchange={() => {
									const hit = ridings.find((r) => r.name.toLowerCase() === typed.trim().toLowerCase());
									if (hit) {
										query.set({ riding: hit.id });
										typed = '';
									}
								}}
							/>
							<datalist id="{id}-list">{#each ridings as r (r.id)}<option value={r.name}></option>{/each}</datalist>
						</label>
					{/snippet}
					<Columns
						height={200}
						format={fmt.cadCompact}
						label="Column chart. Grants to recipients based in {riding.name}: {own.map((r) => `${r.fiscal_year}, ${fmt.cadCompact(r.value)} while ${r.member} was the member`).join('; ')}."
						columns={own.map((r, i) => ({
							key: `${r.fiscal_year}|${r.member}|${r.party}`,
							value: r.value,
							tick: i % 3 === 0 && own.length - i > 2 ? r.fiscal_year : i === own.length - 1 ? r.fiscal_year : '',
							tip: `${r.fiscal_year}, ${r.member}${r.party ? ` (${r.party})` : ''}\n${fmt.cadCompact(r.value)} in ${count(r.grants)} grants\nLargest: ${r.largest_recipient ?? 'not stated'}`,
							tone: 'mark',
							partial: unfinished.has(r.fiscal_year)
						}))}
					/>
					<p>Held by {holders.join('; ')}.{#if own.some((r) => unfinished.has(r.fiscal_year))}{' '}Hatched: the year is not finished.{/if}</p>
				</ChartFrame>
			</Section>
			<Section title="Every riding in one year">
				{#snippet filters()}
					<Select label="Year" bind:value={() => year.fiscal_year, (v) => query.set({ year: v })} options={[...years].reverse().map((y) => ({ value: y.fiscal_year, label: y.fiscal_year }))} />
				{/snippet}
				<p>
					<strong>{fmt.percent(year.linked_share, 0)} of the {count(year.grants)} grants agreed in {year.fiscal_year} are in this table</strong>: {fmt.cadCompact(year.linked_value)} of {fmt.cadCompact(year.value)}. The others state no
					riding, or one we could not match.{#if !year.complete}{' '}The year is not finished.{/if}
				</p>
				<BesideNotes block={d.ridings} />
				<DataTable
					caption="Federal grants by riding, {year.fiscal_year}"
					columns={[{ key: 'riding', label: 'Riding', custom: true }, { key: 'province', label: 'Province' }, ...held]}
					rows={inYear}
					sources={d.sources}
					pageSize={15}
					searchLabel="Search riding, MP, party or recipient"
				>
					{#snippet cell(row)}<a href={query.href({ riding: row.id })} data-sveltekit-reset={false}>{row.riding}</a>{/snippet}
				</DataTable>
				<p>For the grants themselves, see <a href={resolve('/contracts')}>Contracts and grants</a>.</p>
			</Section>
		{/if}
	{/snippet}
</PageShell>

<style>
	p {
		font-size: var(--text-sm);
		max-width: 80ch;
	}
	input {
		border: 1px solid var(--axis);
		border-radius: var(--radius);
		background: var(--surface);
		padding: 0.3rem 0.7rem;
		font-size: var(--text-sm);
		width: 17rem;
		max-width: 100%;
	}
</style>
