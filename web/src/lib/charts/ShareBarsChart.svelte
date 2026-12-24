<!-- 100% bars in a frame, for any rows that split into the same few parts. -->
<script lang="ts" generics="Row extends object">
	import type { Snippet } from 'svelte';
	import type { Column } from '#lib/components/DataTable.svelte';
	import type { SourceRef } from '#lib/data/types.ts';
	import ChartFrame from './ChartFrame.svelte';
	import ShareBars, { type SharePart, type ShareRow } from './marks/ShareBars.svelte';
	import { altText } from './options.ts';

	interface Props {
		title: string;
		description: string;
		data: { headline: string | null; sources: SourceRef[]; rows: Row[] } | null | undefined;
		/** Fields of a row that make up the bar, in order. */
		parts: (SharePart & { key: keyof Row & string })[];
		/** Names a row, and may add a second line. */
		name: (row: Row) => Pick<ShareRow, 'label' | 'note'>;
		columns: Column<Row>[];
		controls?: Snippet;
	}
	let { title, description, data, parts, name, columns, controls }: Props = $props();
	const rows = $derived(data?.rows ?? []);
</script>

<ChartFrame {title} {description} block={data} empty={!rows.length} table={{ columns, rows }} {controls}>
	<ShareBars
		{parts}
		label={altText('Stacked bars', title, data, description)}
		rows={rows.map((r) => ({ ...name(r), values: Object.fromEntries(parts.map((p) => [p.key, Number(r[p.key])])) }))}
	/>
</ChartFrame>
