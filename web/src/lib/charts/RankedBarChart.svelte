<!-- Exported bars in a frame. -->
<script lang="ts">
	import type { Snippet } from 'svelte';
	import type { Column } from '#lib/components/DataTable.svelte';
	import type { RankedBarData, RankedBarRow } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import LevelTag from '#lib/components/LevelTag.svelte';
	import NotNamed from '#lib/components/NotNamed.svelte';
	import { levelCssColor } from '#lib/design/palette.ts';
	import ChartFrame from './ChartFrame.svelte';
	import Bars from './marks/Bars.svelte';

	interface Props {
		title: string;
		description: string;
		data: RankedBarData | null | undefined;
		controls?: Snippet;
	}
	let { title, description, data, controls }: Props = $props();

	const rows = $derived(data?.rows ?? []);
	/** The bar outside the comparison comes first, hatched. */
	const bars = $derived([...(data?.apart ? [{ ...data.apart, apart: true }] : []), ...rows.map((r) => ({ ...r, apart: false }))]);
	const notNamed = $derived(data?.not_named ?? []);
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
	block={data}
	empty={!rows.length}
	table={{ columns, rows: [...bars, ...notNamed] }}
	{controls}
>
	{#if levels.length > 1}
		<ul>
			{#each levels as level (level)}
				<li><LevelTag {level} /></li>
			{/each}
		</ul>
	{/if}
	<!-- A share is read against 100% (or the longest bar, if longer); other measures against the longest bar. -->
	<Bars
		max={data?.unit === 'percent' ? 1 : 0}
		bars={bars.map((row) => ({
			label: row.label,
			note: row.note,
			value: row.value,
			text: fmt.byUnit(row.value, data!.unit),
			color: row.level ? levelCssColor(row.level) : undefined,
			apart: row.apart
		}))}
	/>
	<NotNamed rows={notNamed.map((row) => ({ label: row.label, text: fmt.byUnit(row.value, data!.unit), note: row.note }))} />
</ChartFrame>

<style>
	ul {
		list-style: none;
		padding: 0;
		display: flex;
		gap: var(--s4);
		font-size: var(--text-sm);
	}
</style>
