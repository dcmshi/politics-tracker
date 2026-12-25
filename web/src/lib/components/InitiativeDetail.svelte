<!-- Everything known about one initiative: each signal it raises, with its rule, its ordinary reason, the years and the records behind it. -->
<script lang="ts">
	import { resolve } from '$app/paths';
	import { withQuery } from '#lib/data/query.svelte.ts';
	import type { FlagsData, Initiative, InitiativeSignal, SignalCase, SignalInfo } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import { slug } from '#lib/data/csv.ts';
	import Cited from './Cited.svelte';
	import DataTable, { type Column } from './DataTable.svelte';
	import ScrollArea from './ScrollArea.svelte';
	import SignalBadge from './SignalBadge.svelte';

	let { initiative, signals, marked }: { initiative: Initiative; signals: SignalInfo[]; marked: FlagsData['marked_years'] } = $props();

	const parts = $derived(
		initiative.signals.flatMap((block) => {
			const info = signals.find((s) => s.id === block.signal);
			return info ? [{ block, info }] : [];
		})
	);
	const latest = $derived(initiative.signals.flatMap((s) => s.years.map((y) => y.fiscal_year)).sort().at(-1));
	const explore = $derived(
		initiative.organization_id &&
			withQuery(resolve('/explore'), { gov: initiative.level, year: latest, org: initiative.organization_id, program: initiative.program_id })
	);

	type CaseRow = SignalCase & { when: string };
	const caseRows = (block: InitiativeSignal): CaseRow[] => block.cases.map((c) => ({ ...c, when: c.years.map((y) => y.fiscal_year).join(', ') }));
	const caseColumns = (info: SignalInfo): Column<CaseRow>[] => [
		{ key: 'name', label: 'Name', wide: true },
		{ key: 'detail', label: 'Detail', wide: true, optional: true },
		{ key: 'award_year', label: 'Awarded in', optional: true },
		{ key: 'original_amount', label: 'Value at award', format: 'cad', optional: true },
		{ key: 'amount', label: info.amount_label ?? 'Amount', format: 'cad', optional: true },
		{ key: 'metric', label: info.metric_unit === 'count' ? 'Months late' : 'Growth', format: info.metric_unit, optional: true },
		{ key: 'when', label: 'Years', wide: true }
	];
</script>

<div class="detail">
	{#if explore}
		<p><a href={explore}>See {initiative.program ?? initiative.organization} in Explore</a>: its spending, plan, minister and the year’s contracts, grants or payments.</p>
	{:else if initiative.id !== initiative.level}
		<p>This name matches no organization in the spending data, so it has no page in Explore.</p>
	{/if}
	{#each parts as { block, info } (info.id)}
		<section>
			<SignalBadge label={info.label} />
			<p>{info.measure} {info.rule}</p>
			<p><strong>Ordinary reason:</strong> <Cited text={info.ordinary_reason} source={info.reason_source} /></p>
			{#each (info.period_notes ?? []).filter((n) => block.years.some((y) => n.years.includes(y.fiscal_year))) as n (n.title)}<p><strong>{n.title}.</strong> <Cited text={n.text} source={n.source} /></p>{/each}
			{#if info.section}<p>Every figure tested: <a href="{resolve('/')}{info.section.path.slice(1).replace('{level}', initiative.level)}#{slug(info.section.title)}">{info.section.title}</a>.</p>{/if}
			{#if block.other}
				<p>{info.metric_label}, {info.metric_over === 'highest' ? 'highest year' : 'all years'}: {fmt.byUnit(block.metric, info.metric_unit, true)}. {info.other_reading}: {fmt.byUnit(block.other.metric, info.metric_unit, true)}, or {fmt.cadCompact(block.other.amount)}.</p>
			{/if}
			<ScrollArea label="{info.label}, by year">
				<table>
					<caption class="visually-hidden">{info.label}, by year</caption>
					<thead>
						<tr>
							<th scope="col">Year</th>
							{#if block.years.some((y) => y.metric !== null)}<th scope="col">{info.metric_label}</th>{/if}
							{#if info.amount_label}<th scope="col">{info.amount_label}</th>{/if}
							{#if block.years.some((y) => y.base_amount !== null)}<th scope="col">Measured against</th>{/if}
							{#if block.years.some((y) => y.count !== null)}<th scope="col">Number</th>{/if}
						</tr>
					</thead>
					<tbody>
						{#each block.years as y (y.fiscal_year)}
							<tr>
								<th scope="row">{y.fiscal_year}{#if marked.years.includes(y.fiscal_year)}<small>one of {marked.label}</small>{/if}</th>
								{#if y.metric !== null}<td>{fmt.byUnit(y.metric, info.metric_unit, true)}</td>{/if}
								{#if info.amount_label}<td>{fmt.cadCompact(y.amount)}</td>{/if}
								{#if y.base_amount !== null}<td>{fmt.cadCompact(y.base_amount)}</td>{/if}
								{#if y.count !== null}<td>{fmt.number(y.count)}{#if y.base_count !== null}{' '}of {fmt.number(y.base_count)}{/if}</td>{/if}
							</tr>
						{/each}
					</tbody>
				</table>
			</ScrollArea>
			{#if block.cases.length}
				<DataTable caption="{info.label}: {initiative.organization}" columns={caseColumns(info)} rows={caseRows(block)} totalRows={block.cases_total} pageSize={5} />
			{/if}
		</section>
	{/each}
</div>

<style>
	.detail,
	section {
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		gap: var(--s3);
	}
	section {
		border-top: 1px solid var(--rule);
		padding-top: var(--s3);
	}
	p {
		max-width: 75ch;
	}
	table {
		border-collapse: collapse;
		font-size: var(--text-sm);
	}
	th,
	td {
		padding: var(--s1) var(--s4) var(--s1) 0;
		text-align: right;
		font-variant-numeric: tabular-nums;
		border-bottom: 1px solid var(--rule);
		font-weight: 400;
	}
	thead th {
		font-weight: 600;
		vertical-align: bottom;
	}
	th:first-child {
		text-align: left;
		white-space: nowrap;
	}
	small {
		display: block;
		color: var(--ink-2);
	}
</style>
