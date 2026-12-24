<!-- People per pay band, with the legal line and the same line after inflation. Opens on the newest year; the slider only moves when the reader moves it. -->
<script lang="ts">
	import type { Column } from '#lib/components/DataTable.svelte';
	import type { PayDistributionData } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import ChartFrame from './ChartFrame.svelte';
	import Columns, { type ColumnMark } from './marks/Columns.svelte';
	import { altText } from './options.ts';

	let { title, description, data }: { title: string; description: string; data: PayDistributionData | null | undefined } = $props();
	const id = $props.id();
	const years = $derived(data?.years ?? []);
	let picked = $state<number | null>(null);
	const index = $derived(Math.min(picked ?? years.length - 1, years.length - 1));
	const year = $derived(years[index]);
	/** One height scale for every year, so growth can be seen. */
	const max = $derived(Math.max(0, ...years.flatMap((y) => y.bins)));
	const from = (i: number) => data!.bin_start + i * data!.bin_width;
	const band = (i: number) => (from(i) >= data!.top_code ? `${fmt.cadFull(from(i))} or more` : `${fmt.cadFull(from(i))} to ${fmt.cadFull(from(i + 1))}`);
	const marks: ColumnMark[] = $derived(
		(year?.bins ?? []).map((n, i) => ({
			key: String(i),
			value: n,
			tick: from(i) === data!.top_code ? `${fmt.cadCompact(from(i))}+` : i % 5 === 0 ? fmt.cadCompact(from(i)) : '',
			tip: `${band(i)}\n${fmt.number(n)} people`,
			// A band the line runs through stays grey: part of it is below the line.
			tone: from(i) >= year.indexed_threshold ? 'mark' : 'plain'
		}))
	);
	const place = (dollars: number) => Math.min(100, ((dollars - data!.bin_start) / data!.bin_width / year.bins.length) * 100);
	const rows = $derived((year?.bins ?? []).map((n, i) => ({ start: from(i), band: band(i), people: n })));
	const columns: Column<(typeof rows)[number]>[] = $derived([
		{ key: 'band', label: 'Pay', sortKey: 'start' },
		{ key: 'people', label: `People in ${year?.year ?? ''}`, format: 'count' }
	]);
</script>

<ChartFrame {title} {description} block={data} empty={!years.length} table={{ columns, rows }}>
	{#snippet controls()}
		{#if years.length > 1}
			<label for="{id}-y">Year</label>
			<input
				id="{id}-y"
				type="range"
				min="0"
				max={years.length - 1}
				value={index}
				aria-valuetext={String(year.year)}
				oninput={(e) => (picked = e.currentTarget.valueAsNumber)}
			/>
			<strong>{year.year}</strong>
		{/if}
	{/snippet}
	<p aria-live="polite">
		{year.year}: <b>{fmt.number(year.headcount)}</b> people paid {fmt.cadFull(data!.bin_start)} or more;
		<b class="over">{fmt.number(year.indexed)}</b> above {fmt.cadFull(year.indexed_threshold)}, the same line after inflation.
	</p>
	<Columns
		columns={marks}
		{max}
		joined
		height={260}
		format={(v) => (v >= 1000 ? `${fmt.number(v / 1000)}K` : String(v))}
		label={altText('Histogram', title, data, description)}
		guides={[
			{ at: 0, label: `Legal line, ${fmt.cadFull(data!.bin_start)}` },
			{ at: place(year.indexed_threshold), label: `After inflation, ${fmt.cadFull(year.indexed_threshold)}`, strong: true }
		]}
	/>
</ChartFrame>

<style>
	label {
		font-size: var(--text-sm);
	}
	input {
		flex: 0 1 20rem;
		accent-color: var(--mark);
	}
	p {
		font-size: var(--text-sm);
	}
	.over {
		border-bottom: 3px solid var(--mark);
	}
</style>
