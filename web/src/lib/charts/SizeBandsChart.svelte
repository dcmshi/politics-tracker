<!-- Two bars per size of contract: its share of all contracts against its share of all dollars. -->
<script lang="ts">
	import type { Column } from '#lib/components/DataTable.svelte';
	import type { SizeBandRow, SizeBandsData } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import ChartFrame from './ChartFrame.svelte';
	import { altText } from './options.ts';
	import { linear } from './scale.ts';

	let { title, description, data }: { title: string; description: string; data: SizeBandsData | null | undefined } = $props();
	const rows = $derived(data?.rows ?? []);
	const scale = $derived(linear(0, Math.max(0, ...rows.flatMap((r) => [r.contract_share, r.value_share]))));
	const share = (v: number) => (v > 0 && v < 0.01 ? fmt.percent(v, v < 0.001 ? 2 : 1) : fmt.percent(v, 0));
	const columns: Column<SizeBandRow>[] = [
		{ key: 'label', label: 'Contract size' },
		{ key: 'contracts', label: 'Contracts', format: 'count' },
		{ key: 'contract_share', label: 'Share of contracts', format: 'percent' },
		{ key: 'value', label: 'Value', format: 'cad' },
		{ key: 'value_share', label: 'Share of dollars', format: 'percent' },
		{ key: 'non_competitive_value', label: 'Of which without competition', format: 'cad' },
		{ key: 'advance_notice_value', label: 'Of which after an advance notice', format: 'cad' }
	];
</script>

<ChartFrame {title} description="{description}{data ? ` ${data.period_label}.` : ''}" block={data} empty={!rows.length} table={{ columns, rows }}>
	<ul>
		<li><span class="key count"></span>Share of contracts</li>
		<li><span class="key value"></span>Share of dollars</li>
	</ul>
	<div role="img" aria-label={altText('Paired bar chart', title, data, description)}>
		{#each rows as r (r.label)}
			<div class="row">
				<span class="label">{r.label}</span>
				<span class="bars">
					<span class="line"><i class="count" style:width="{scale.at(r.contract_share) * 0.78}%"></i>{share(r.contract_share)} <small>{fmt.number(r.contracts)}</small></span>
					<span class="line"><i class="value" style:width="{scale.at(r.value_share) * 0.78}%"></i>{share(r.value_share)} <small>{fmt.cadCompact(r.value)}</small></span>
				</span>
			</div>
		{/each}
	</div>
</ChartFrame>

<style>
	ul {
		list-style: none;
		padding: 0;
		display: flex;
		flex-wrap: wrap;
		gap: var(--s1) var(--s4);
		font-size: var(--text-xs);
	}
	.key {
		display: inline-block;
		width: 11px;
		height: 11px;
		border-radius: 2px;
		margin-right: 0.4rem;
	}
	.row {
		display: grid;
		grid-template-columns: minmax(6.5rem, 22%) 1fr;
		gap: var(--s3);
		align-items: center;
		padding: 0.35rem 0;
		border-top: 1px solid var(--rule);
		font-size: var(--text-sm);
		line-height: 1.25;
	}
	.bars {
		display: grid;
		gap: 2px;
	}
	.line {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		font-size: var(--text-xs);
		font-weight: 600;
		white-space: nowrap;
		font-variant-numeric: tabular-nums;
	}
	i {
		height: 12px;
		min-width: 2px;
		border-radius: 0 3px 3px 0;
	}
	small {
		font-size: 0.75rem;
		font-weight: 400;
		color: var(--ink-2);
	}
	.count {
		background: var(--pair-2);
	}
	.value {
		background: var(--mark);
	}
</style>
