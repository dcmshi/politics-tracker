<!-- Revenue minus spending, one column a year around zero. Every column is from one count; what the final accounts say of a year is in its hover text and the table. -->
<script lang="ts">
	import type { Column } from '#lib/components/DataTable.svelte';
	import type { BalanceData, BalanceRow } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import ChartFrame from './ChartFrame.svelte';
	import Columns, { type ColumnMark } from './marks/Columns.svelte';
	import { altText } from './options.ts';

	let { title, description, data }: { title: string; description: string; data: BalanceData | null | undefined } = $props();
	const rows = $derived(data?.rows ?? []);
	const full = $derived(rows.filter((r) => !r.partial_label));
	const lowest = $derived(Math.min(...full.map((r) => r.balance)));
	const columnsShown: ColumnMark[] = $derived(
		rows.map((r, i) => ({
			key: r.fiscal_year,
			value: r.balance,
			tick: i % 4 === 0 && rows.length - i > 3 ? r.fiscal_year : r === rows.at(-1) ? r.fiscal_year : '',
			tip: `${r.fiscal_year}${r.partial_label ? ` (${r.partial_label})` : ''}\n${fmt.cadCompact(r.balance)}: revenue ${fmt.cadCompact(r.revenue)}, spending ${fmt.cadCompact(r.spending)}${r.final_balance === null ? '' : `\nIn the final accounts: ${fmt.cadCompact(r.final_balance)}, spending ${fmt.cadCompact(r.final_spending)}`}`,
			tone: r === full.at(-1) ? 'mark' : 'plain',
			partial: !!r.partial_label,
			label: r === full.at(-1) || r.balance === lowest ? fmt.cadCompact(r.balance) : undefined
		}))
	);
	const partial = $derived(rows.find((r) => r.partial_label));
	const columns: Column<BalanceRow>[] = [
		{ key: 'fiscal_year', label: 'Year' },
		{ key: 'revenue', label: 'Revenue', format: 'cad' },
		{ key: 'spending', label: 'Spending', format: 'cad' },
		{ key: 'balance', label: 'Revenue minus spending', format: 'cad' },
		{ key: 'final_spending', label: 'Spending in the final accounts', format: 'cad' },
		{ key: 'final_balance', label: 'Result in the final accounts', format: 'cad' },
		{ key: 'partial_label', label: 'Part year' }
	];
</script>

<ChartFrame {title} {description} block={data} empty={!rows.length} table={{ columns, rows: [...rows].reverse() }}>
	<Columns columns={columnsShown} format={fmt.cadCompact} label={altText('Column chart', title, data, description)} height={260} />
	{#if partial}<p>Hatched: {partial.fiscal_year}, {partial.partial_label}. Not comparable with full years.</p>{/if}
</ChartFrame>

<style>
	p {
		font-size: var(--text-xs);
		color: var(--ink-2);
	}
</style>
