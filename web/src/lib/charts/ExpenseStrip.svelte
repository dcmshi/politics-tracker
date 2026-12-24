<!--
	One dot per member of one group (MPs, senators or MPPs), with the median and the middle
	80%. No ranking: a reader finds a member by name, in words. Party is grey unless picked.
-->
<script lang="ts">
	import type { Column } from '#lib/components/DataTable.svelte';
	import Segmented from '#lib/components/Segmented.svelte';
	import type { ExpenseSpreadData, PersonRow, SpreadMeasure } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import ChartFrame from './ChartFrame.svelte';
	import { altText } from './options.ts';
	import { linear } from './scale.ts';

	interface Props {
		title: string;
		description: string;
		data: ExpenseSpreadData | null | undefined;
		/** Everyone; the chart picks its own group. */
		people: PersonRow[];
	}
	let { title, description, data, people }: Props = $props();
	const id = $props.id();

	let key = $state<SpreadMeasure['key']>('total_expenses');
	let search = $state('');
	let party = $state('');
	const measure = $derived(data?.measures.find((m) => m.key === key) ?? data?.measures[0]);
	const members = $derived(
		people
			.filter((p) => p.role === data?.role && measure && p[measure.key] !== null)
			.map((p) => ({ name: p.name, party: p.party, district: p.district, value: p[measure!.key] as number }))
			.sort((a, b) => a.value - b.value || (a.name < b.name ? -1 : 1))
	);
	const parties = $derived([...new Set(members.flatMap((m) => (m.party ? [m.party] : [])))].sort());
	// Position, not length, carries the value, so the axis need not start at zero.
	const scale = $derived(linear(members[0]?.value ?? 0, members.at(-1)?.value ?? 1));

	const BINS = 48;
	const STEP = 7;
	/** Dots that share a narrow column are stacked away from the middle, so none hides another. */
	const dots = $derived.by(() => {
		const column = new Map<number, number>();
		return members.map((m) => {
			const bin = Math.round((scale.at(m.value) / 100) * BINS);
			const n = column.get(bin) ?? 0;
			column.set(bin, n + 1);
			return { ...m, x: (bin / BINS) * 100, y: (n % 2 ? 1 : -1) * Math.ceil(n / 2) * STEP };
		});
	});
	const half = $derived(Math.max(24, ...dots.map((d) => Math.abs(d.y))) + 10);

	const found = $derived.by(() => {
		const q = search.trim().toLowerCase();
		if (!q) return null;
		const matches = members.filter((m) => m.name.toLowerCase().includes(q));
		return matches.find((m) => m.name.toLowerCase() === q) ?? (matches.length === 1 ? matches[0] : null);
	});
	const sentence = $derived.by(() => {
		if (!found || !measure) return '';
		const gap = found.value - measure.median;
		const where = found.value < measure.low ? 'below the middle 80%' : found.value > measure.high ? 'above the middle 80%' : 'within the middle 80%';
		const against = Math.round(gap) === 0 ? 'the same as' : `${fmt.cadFull(Math.abs(gap))} ${gap > 0 ? 'above' : 'below'}`;
		return `${found.name}${found.district ? ` (${found.district})` : ''}: ${fmt.cadFull(found.value)}, ${against} the median and ${where}.`;
	});

	type Row = (typeof members)[number];
	const byName = $derived([...members].sort((a, b) => (a.name < b.name ? -1 : 1)));
	const columns: Column<Row>[] = $derived([
		{ key: 'name', label: 'Name' },
		...(parties.length ? [{ key: 'party', label: 'Party' } as const] : []),
		{ key: 'value', label: measure?.label ?? '', format: 'cad' }
	]);
</script>

<ChartFrame
	{title}
	description="{description}{data ? ` ${data.period_label}.` : ''}"
	block={data}
	headline={measure?.headline}
	empty={!members.length}
	table={{ columns, rows: byName }}
>
	{#snippet controls()}
		{#if data && data.measures.length > 1}
			<Segmented legend="Expense shown" bind:value={() => measure!.key, (v) => (key = v)} options={data.measures.map((m) => ({ value: m.key, label: m.label }))} />
		{/if}
		<label>
			Find a member
			<input type="search" list="{id}-names" bind:value={search} />
		</label>
		<datalist id="{id}-names">{#each byName as m, i (i)}<option value={m.name}></option>{/each}</datalist>
		{#if parties.length > 1}
			<label>
				Highlight party
				<select class="btn" bind:value={party}>
					<option value="">None</option>
					{#each parties as p (p)}<option>{p}</option>{/each}
				</select>
			</label>
		{/if}
	{/snippet}

	<div role="img" aria-label={altText('Dot strip', title, { headline: measure?.headline }, description)}>
		<div class="plot" style:height="{half * 2}px">
			{#each scale.ticks as t (t)}<i class="grid" style:left="{scale.at(t)}%"></i>{/each}
			<div class="band" style:left="{scale.at(measure!.low)}%" style:right="{100 - scale.at(measure!.high)}%"></div>
			{#each dots as d, i (i)}
				<b
					class={{ on: party && d.party === party, off: !!party && d.party !== party, 'tip-left': d.x > 55 }}
					style:left="{d.x}%"
					style:top="calc(50% + {d.y}px)"
					data-tip="{d.name}{d.party ? `, ${d.party}` : ''}
{fmt.cadFull(d.value)}"
				></b>
			{/each}
			<i class="median" style:left="{scale.at(measure!.median)}%"></i>
			{#if found}<i class="found" style:left="{scale.at(found.value)}%"></i>{/if}
		</div>
		<div class="axis">{#each scale.ticks as t (t)}<span style:left="{scale.at(t)}%">{fmt.cadCompact(t)}</span>{/each}</div>
	</div>
	<p>
		Line: median, {fmt.cadFull(measure!.median)}. Shaded: the middle 80% of {fmt.number(measure!.members)} {data!.label}, {fmt.cadFull(measure!.low)} to
		{fmt.cadFull(measure!.high)}.
	</p>
	<p class="answer" aria-live="polite">{sentence || (search.trim() ? 'No single member matches that name.' : '')}</p>
</ChartFrame>

<style>
	label {
		font-size: var(--text-xs);
		font-weight: 550;
	}
	input {
		border: 1px solid var(--axis);
		border-radius: var(--radius);
		background: var(--surface);
		padding: 0.3rem 0.6rem;
		width: 11rem;
	}
	.plot,
	.axis {
		position: relative;
		margin-inline: 14px;
	}
	.axis {
		height: 1.4em;
		font-size: 0.75rem;
		color: var(--ink-2);
	}
	.axis span {
		position: absolute;
		transform: translateX(-50%);
	}
	i {
		position: absolute;
		top: 0;
		bottom: 0;
		pointer-events: none;
	}
	.grid {
		border-left: 1px solid var(--rule);
	}
	.band {
		position: absolute;
		inset-block: 0;
		background: var(--surface-2);
	}
	.median {
		border-left: 2px solid var(--ink);
	}
	.found {
		border-left: 3px solid var(--mark);
		margin-left: -1.5px;
	}
	.found::before {
		content: '▼';
		position: absolute;
		top: -0.9rem;
		left: -0.5rem;
		color: var(--mark);
		font-size: 0.75rem;
		font-style: normal;
	}
	b {
		position: absolute;
		width: 6px;
		height: 6px;
		margin: -3px 0 0 -3px;
		border-radius: 50%;
		background: var(--pair-2);
	}
	b.on {
		background: var(--mark);
		width: 8px;
		height: 8px;
		margin: -4px 0 0 -4px;
	}
	b.off {
		background: var(--quiet);
	}
	p {
		font-size: var(--text-xs);
		color: var(--ink-2);
	}
	.answer {
		font-size: var(--text-sm);
		color: var(--ink);
		font-weight: 600;
	}
	.answer:empty {
		display: none;
	}
</style>
