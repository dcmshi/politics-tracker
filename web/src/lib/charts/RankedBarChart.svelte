<!-- Plain HTML bars: long names wrap, and screen readers get a real list. -->
<script lang="ts">
	import type { Column } from '#lib/components/DataTable.svelte';
	import type { RankedBarData, RankedBarRow } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import { levelCssColor } from '#lib/design/palette.ts';
	import ChartFrame from './ChartFrame.svelte';

	interface Props {
		title: string;
		description: string;
		data: RankedBarData | null | undefined;
	}
	let { title, description, data }: Props = $props();

	const rows = $derived(data?.rows ?? []);
	// A share is read against 100% (or the longest bar, if longer); other measures against the longest bar.
	const max = $derived(Math.max(...rows.map((r) => r.value), data?.unit === 'percent' ? 1 : 0));
	const levels = $derived([...new Set(rows.flatMap((r) => (r.level ? [r.level] : [])))]);

	const columns: Column<RankedBarRow>[] = $derived([
		{ key: 'label', label: 'Name' },
		...(levels.length ? [{ key: 'level', label: 'Government', format: 'level' } as const] : []),
		{ key: 'value', label: 'Value', format: data?.unit ?? 'count' },
		...(rows.some((r) => r.note) ? [{ key: 'note', label: 'Note' } as const] : [])
	]);
</script>

<ChartFrame
	{title}
	description="{description}{data ? ` ${data.period_label}.` : ''}"
	sources={data?.sources}
	state={!data ? 'missing' : rows.length ? 'ready' : 'empty'}
	table={{ columns, rows }}
>
	{#if levels.length > 1}
		<ul class="legend">
			{#each levels as level (level)}
				<li><span class="key" style:background={levelCssColor(level)}></span>{fmt.LEVEL_LABEL[level]}</li>
			{/each}
		</ul>
	{/if}
	<ol>
		{#each rows as row, i (i)}
			<li title="{row.label}: {fmt.byUnit(row.value, data!.unit, true)}">
				<span class="label">{row.label}{#if row.note}<span class="note">{row.note}</span>{/if}</span>
				<span class="track">
					<span
						class="bar"
						style:width="{max ? (row.value / max) * 100 : 0}%"
						style:background={row.level ? levelCssColor(row.level) : 'var(--cat-1)'}
					></span>
					<span class="value">{fmt.byUnit(row.value, data!.unit)}</span>
				</span>
			</li>
		{/each}
	</ol>
</ChartFrame>

<style>
	ol,
	ul {
		list-style: none;
		padding: 0;
	}
	ol {
		display: grid;
		gap: var(--s2);
	}
	ol li {
		display: grid;
		grid-template-columns: minmax(8rem, 38%) 1fr;
		gap: var(--s3);
		align-items: center;
		font-size: var(--text-sm);
		line-height: 1.3;
	}
	.note {
		display: block;
		color: var(--ink-2);
		font-size: var(--text-xs);
	}
	.track {
		display: flex;
		align-items: center;
		gap: var(--s2);
		border-left: 1px solid var(--axis);
		/* Room for the value after the longest bar. */
		padding-right: 4rem;
	}
	.bar {
		height: 14px;
		min-width: 1px;
		flex-shrink: 0;
		border-radius: 0 4px 4px 0;
	}
	.value {
		font-variant-numeric: tabular-nums;
	}
	.legend {
		display: flex;
		gap: var(--s4);
		font-size: var(--text-sm);
	}
	.key {
		display: inline-block;
		width: 12px;
		height: 12px;
		border-radius: 2px;
		margin-right: var(--s2);
	}
</style>
