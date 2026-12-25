<!-- By how much each year's result changed between the monthly accounts and the final ones, one column a year around zero. -->
<script lang="ts">
	import type { Column } from '#lib/components/DataTable.svelte';
	import type { BalanceChangeData, BalanceChangeRow } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import ChartFrame from './ChartFrame.svelte';
	import Columns, { type ColumnMark } from './marks/Columns.svelte';
	import { altText } from './options.ts';

	let { title, description, data }: { title: string; description: string; data: BalanceChangeData | null | undefined } = $props();
	const rows = $derived(data?.rows ?? []);
	const signed = (v: number) => `${v > 0 ? '+' : ''}${fmt.cadCompact(v)}`;
	const columnsShown: ColumnMark[] = $derived(
		rows.map((r, i) => ({
			key: r.fiscal_year,
			value: r.change,
			tick: i % 4 === 0 && rows.length - i > 3 ? r.fiscal_year : r === rows.at(-1) ? r.fiscal_year : '',
			tip: `${r.fiscal_year}${r.restated ? ' (corrected later)' : ''}\n${signed(r.change)}: from ${fmt.cadCompact(r.monthly)} to ${fmt.cadCompact(r.final)}\nRevenue ${signed(r.revenue)}, program spending ${signed(r.program_spending)}, interest ${signed(r.interest)}`,
			tone: r === rows.at(-1) ? 'mark' : 'plain',
			partial: r.restated,
			label: r === rows.at(-1) ? signed(r.change) : undefined
		}))
	);
	const columns: Column<BalanceChangeRow>[] = [
		{ key: 'fiscal_year', label: 'Year' },
		{ key: 'monthly', label: 'Result in the monthly accounts', format: 'cad' },
		{ key: 'final', label: 'Result in the final accounts', format: 'cad' },
		{ key: 'change', label: 'Change', format: 'cad' },
		{ key: 'revenue', label: 'More revenue', format: 'cad' },
		{ key: 'program_spending', label: 'More program spending', format: 'cad' },
		{ key: 'interest', label: 'More interest', format: 'cad' }
	];
</script>

<ChartFrame {title} {description} block={data} empty={!rows.length} table={{ columns, rows: [...rows].reverse() }}>
	<Columns columns={columnsShown} format={fmt.cadCompact} label={altText('Column chart', title, data, description)} height={240} />
	<p>The usual change is the middle one, whatever its direction.{#if rows.some((r) => r.restated)}{' '}Hatched: years whose final accounts were corrected later, left out of it.{/if}</p>
</ChartFrame>

<style>
	p {
		font-size: var(--text-xs);
		color: var(--ink-2);
	}
</style>
