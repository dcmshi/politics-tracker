<!--
	Initiatives that raise a signal, one signal at a time, in dollars or by how often it recurred.
	Everything about a signal (name, threshold, ordinary reason) comes with the data.
-->
<script lang="ts">
	import ChartFrame from '#lib/charts/ChartFrame.svelte';
	import { LEVELS, levelsIn } from '#lib/data/levels.ts';
	import { Query } from '#lib/data/query.svelte.ts';
	import { SECTOR_LABEL } from '#lib/data/sectors.ts';
	import type { FlagsData, Initiative, SectorKey } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import Cited from './Cited.svelte';
	import type { Column } from './DataTable.svelte';
	import EmptyState from './EmptyState.svelte';
	import InitiativeDetail from './InitiativeDetail.svelte';
	import LevelFilter from './LevelFilter.svelte';
	import MoreFilters from './MoreFilters.svelte';
	import Segmented from './Segmented.svelte';
	import Select from './Select.svelte';

	let { data }: { data: FlagsData } = $props();
	const query = new Query();
	const SHOWN = 12;

	const signals = $derived(data.signals ?? []);
	const all = $derived(data.initiatives ?? []);
	/** One initiative, when a link from Explore asks for it. */
	const only = $derived(all.find((i) => i.id === query.get('initiative')));
	const info = $derived(signals.find((s) => s.id === query.get('signal')) ?? signals[0]);
	const level = $derived(levelsIn(all).find((l) => l === query.get('gov')) ?? 'all');
	const sector = $derived(query.get('sector') ?? 'all');
	const order = $derived((['amount', 'years'] as const).find((o) => o === query.get('order')) ?? info?.order ?? 'amount');
	const outside = $derived(query.get('years') === 'outside');
	const marked = $derived(data.marked_years);
	/** Filters set, besides the signal itself. */
	const set = $derived(['gov', 'sector', 'order', 'years'].filter((name) => query.get(name)).length);

	const raising = $derived(all.filter((i) => i.signals.some((s) => s.signal === info?.id)));
	const sectors = $derived((Object.keys(SECTOR_LABEL) as SectorKey[]).filter((s) => raising.some((i) => i.sector === s)));
	const placed = $derived(raising.filter((i) => (level === 'all' || i.level === level) && (sector === 'all' || i.sector === sector)));

	const row = (i: Initiative) => {
		const block = i.signals.find((s) => s.signal === info.id)!;
		const years = outside ? block.years.filter((y) => !marked.years.includes(y.fiscal_year)) : block.years;
		const amounts = years.flatMap((y) => (y.amount === null ? [] : [y.amount]));
		return {
			initiative: i,
			id: i.id,
			name: i.program ? i.program : i.organization,
			organization: i.organization,
			level: i.level,
			years: years.length,
			when: years.map((y) => y.fiscal_year).join(', '),
			marked: years.filter((y) => marked.years.includes(y.fiscal_year)).length,
			amount: amounts.length ? amounts.reduce((a, v) => a + v, 0) : null,
			other: block.other?.metric ?? null,
			metric: outside ? Math.max(...years.map((y) => y.metric ?? block.metric)) : block.metric,
			others: i.signals.length - 1
		};
	};
	const rows = $derived(
		info
			? placed
					.map(row)
					.filter((r) => r.years)
					.sort((a, b) => (order === 'years' ? b.years - a.years : 0) || (b.amount ?? 0) - (a.amount ?? 0) || b.metric - a.metric)
			: []
	);
	type Row = (typeof rows)[number];
	/** Left out because every one of its years is a marked one. */
	const hidden = $derived(outside ? placed.length - rows.length : 0);

	/** A signal without dollars is drawn by its own measure. */
	const size = (r: Row) => Math.max(0, info.amount_label ? (r.amount ?? 0) : r.metric);
	const longest = $derived(Math.max(0, ...rows.map(size)));

	let expanded = $state(false);
	let opened = $state<Record<string, boolean>>({});
	const shown = $derived(expanded ? rows : rows.slice(0, SHOWN));

	const columns: Column<Row>[] = $derived([
		{ key: 'name', label: 'Program or organization', wide: true },
		{ key: 'organization', label: 'Organization', wide: true },
		{ key: 'level', label: 'Government', format: 'level' },
		{ key: 'years', label: 'Years raised', format: 'count' },
		{ key: 'when', label: 'Which years', wide: true },
		{ key: 'metric', label: info?.metric_label ?? '', format: info?.metric_unit },
		...(info?.other_reading ? [{ key: 'other', label: info.other_reading, format: info.metric_unit, optional: true } as const] : []),
		...(info?.amount_label ? [{ key: 'amount', label: info.amount_label, format: 'cad' } as const] : [])
	]);
	const what = (r: Row) =>
		[
			...(r.name === r.organization ? [] : [r.organization]),
			LEVELS[r.level].label,
			`${r.years} ${r.years === 1 ? 'year' : 'years'}${r.marked ? `, ${r.marked === r.years ? 'only' : `${r.marked} of them`} in ${marked.label}` : ''}`,
			`${info.metric_label.toLowerCase()}: ${info.metric_over === 'highest' && r.years > 1 ? 'up to ' : ''}${fmt.byUnit(r.metric, info.metric_unit, true)}`,
			...(r.other === null ? [] : [`${info.other_reading?.toLowerCase()}: ${fmt.byUnit(r.other, info.metric_unit, true)}`]),
			...(r.others ? [`${r.others} other ${r.others === 1 ? 'signal' : 'signals'}`] : [])
		].join(' · ');
</script>

{#if !info}
	<EmptyState kind="missing" />
{:else if only}
	<article>
		<h2>{only.program ?? only.organization}</h2>
		{#if only.program}<p>{only.organization}, {LEVELS[only.level].label}</p>{:else}<p>{LEVELS[only.level].label}</p>{/if}
		<p><a href={query.href({ initiative: null })} data-sveltekit-reset={false}>Show every initiative</a></p>
		<InitiativeDetail initiative={only} {signals} {marked} />
	</article>
{:else}
	<ChartFrame title={info.label} description="{info.measure} {info.rule}" block={info} empty={!raising.length} table={{ columns, rows }}>
		{#snippet controls()}
			<Select
				label="Signal"
				bind:value={() => info.id, (id) => query.set({ signal: id, order: null })}
				options={signals.map((s) => ({ value: s.id, label: `${s.label} (${s.initiatives})` }))}
			/>
			<MoreFilters active={set}>
				<LevelFilter bind:value={() => level, (v) => query.set({ gov: v === 'all' ? null : v })} levels={levelsIn(raising)} />
				{#if sectors.length > 1}
					<Select
						label="Sector"
						bind:value={() => sector, (v) => query.set({ sector: v === 'all' ? null : v })}
						options={[{ value: 'all', label: 'All sectors' }, ...sectors.map((s) => ({ value: s as string, label: SECTOR_LABEL[s] }))]}
					/>
				{/if}
				<Segmented
					legend="Order"
					bind:value={() => order, (v) => query.set({ order: v === info.order ? null : v })}
					options={[
						{ value: 'years', label: 'Most years first' },
						{ value: 'amount', label: info.amount_label ? 'Most dollars first' : 'Largest share first' }
					]}
				/>
				<Segmented
					legend="Years counted"
					bind:value={() => (outside ? 'outside' : 'all'), (v) => query.set({ years: v === 'outside' ? v : null })}
					options={[
						{ value: 'all', label: 'All years' },
						{ value: 'outside', label: `Without ${marked.label}` }
					]}
				/>
			</MoreFilters>
		{/snippet}
		<p><strong>Ordinary reason:</strong> <Cited text={info.ordinary_reason} source={info.reason_source} /></p>
		{#each info.period_notes ?? [] as n (n.title)}<p><strong>{n.title}.</strong> <Cited text={n.text} source={n.source} /></p>{/each}
		<p class="count" aria-live="polite">
			{rows.length.toLocaleString('en-CA')}
			{rows.length === 1 ? 'result' : 'results'}{#if hidden}; {hidden.toLocaleString('en-CA')} more raised it only in {marked.label} ({marked.years.join(', ')}){/if}. Bars show {(info.amount_label ?? info.metric_label).toLowerCase()}, added over the years listed. Open one for its years, records and other signals.
		</p>
		<ul>
			{#each shown as r (r.id)}
				<li>
					<details bind:open={opened[r.id]}>
						<summary>
							<span class="name">{r.name}</span>
							<span class="what">{what(r)}</span>
							<span class="track">
								<span class="bar" style:width="{longest ? (size(r) / longest) * 100 : 0}%"></span>
								<span class="value">{info.amount_label ? fmt.cadCompact(r.amount) : fmt.byUnit(r.metric, info.metric_unit, true)}</span>
							</span>
						</summary>
						{#if opened[r.id]}<div class="open"><InitiativeDetail initiative={r.initiative} {signals} {marked} /></div>{/if}
					</details>
				</li>
			{:else}
				<li>Nothing raises this signal with these filters.</li>
			{/each}
		</ul>
		{#if rows.length > SHOWN}
			<button class="btn" onclick={() => (expanded = !expanded)}>{expanded ? `Show the first ${SHOWN}` : `Show all ${rows.length.toLocaleString('en-CA')}`}</button>
		{/if}
	</ChartFrame>
{/if}

<style>
	article {
		background: var(--surface);
		border: 1px solid var(--rule);
		border-radius: var(--radius);
		padding: var(--s5);
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		gap: var(--s2);
		font-size: var(--text-sm);
	}
	p {
		font-size: var(--text-sm);
		max-width: 80ch;
	}
	.count,
	.what {
		color: var(--ink-2);
		font-size: var(--text-xs);
	}
	ul {
		list-style: none;
		padding: 0;
	}
	li {
		border-top: 1px solid var(--rule);
		font-size: var(--text-sm);
	}
	summary {
		cursor: pointer;
		display: grid;
		grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
		column-gap: var(--s4);
		align-items: center;
		padding: var(--s2) 0;
		line-height: 1.35;
	}
	summary:hover .name {
		text-decoration: underline;
	}
	.name {
		font-weight: 600;
		color: var(--accent);
	}
	.what {
		grid-row: 2;
	}
	.track {
		grid-area: 1 / 2 / span 2;
		display: flex;
		align-items: center;
		border-left: 1px solid var(--axis);
		padding-right: 4.9rem;
	}
	.bar {
		background: var(--mark);
		height: 14px;
		min-width: 1px;
		flex-shrink: 0;
		border-radius: 0 4px 4px 0;
	}
	.value {
		margin-left: var(--s2);
		font-variant-numeric: tabular-nums;
	}
	.open {
		padding: var(--s2) 0 var(--s5) var(--s4);
		border-left: 2px solid var(--rule);
		margin-left: 2px;
	}
	button {
		align-self: start;
	}
	@media (max-width: 40rem) {
		article {
			padding: var(--s4);
		}
		summary {
			grid-template-columns: minmax(0, 1fr);
		}
		.track {
			grid-area: 3 / 1;
			margin-top: var(--s1);
		}
	}
</style>
